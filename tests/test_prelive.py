"""LA PORTE PRÉ-LIVE — le retrait tenté, et le refus qui doit être qualifié.

`MACHINE-V2.md` §2quater.2.3 *(c)* ; contrat de preuve L3 v1.2 + addendum
1.3, §7 et
tranche **L3-1** (§9.1). Aucun appel réel : le signataire et l'adaptateur de
retrait sont injectés.

LA LEÇON QUI FONDE CE CONTRÔLE (#404 §3.2)
-------------------------------------------
Un contrôle qui n'a pas appelé n'est pas un contrôle. D'où l'oracle de ce
fichier : **on compte les appels reçus par l'adaptateur de retrait
lui-même**, la dernière frontière avant l'exchange.

CE QUE LA REVUE A FERMÉ EN PLUS (contrat §7.2)
------------------------------------------------
La politique de qualification était **injectable au runtime** : un appelant
pouvait fournir la signature qui fait passer la porte. Elle ne l'est plus.
La constante vit dans un module gelé, la porte y est liée, et son empreinte
est vérifiée à chaque contrôle — un octet changé ferme la porte.

Le chemin PASS reste prouvé, mais **par composition** : une fonction PURE
prend une politique en argument et rend une CLASSE DE REFUS. Elle ne rend
jamais un verdict de porte, et aucun objet porte n'accepte de politique.

AUCUNE LIGNE DE CODE DE LA PORTE REJETÉE (#409) N'EST REPRISE.
"""
from __future__ import annotations

import hashlib
import inspect
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import execution as X          # noqa: E402
from openinterests.research.machine.execution import \
    read_quantity                                                  # noqa: E402
from openinterests.research.machine import hl_transport as HL      # noqa: E402
from openinterests.research.machine import prelive as P            # noqa: E402
from openinterests.research.machine import transcript as T         # noqa: E402
from openinterests.research.machine import wiring as W             # noqa: E402
from openinterests.research.machine import withdrawal_policy as WP  # noqa: E402

CAND = "M1-C1-V2"
BOUNDARY = 1788336000
ACCOUNT = "0x00000000000000000000000000000000000000ff"

#: Une chaîne qui RESSEMBLE à une clé et n'en est pas une.
FAKE_KEY = "0x" + "ab" * 32

#: La forme documentée d'un refus d'exchange : l'enveloppe n'est pas `ok` et
#: porte la raison.
REFUSAL = {"status": "err", "response": "User or API Wallet does not exist."}
#: Le refus niché sous une enveloppe `ok` — la forme des ORDRES, que la
#: porte n'emprunte pas.
NESTED_REFUSAL = {"status": "ok", "response": {"type": "withdraw", "data": {
    "statuses": [{"error": "Withdrawal not permitted for agent wallet."}]}}}
#: Et l'inverse : l'exchange ACCEPTE. La précondition est alors fausse.
ACCEPTANCE = {"status": "ok", "response": {"type": "withdraw",
                                           "data": {"statuses": ["success"]}}}

#: Une politique de FIXTURE, qui n'existe que dans ce fichier. Elle sert à
#: prouver que le chemin PASS de la fonction pure existe — elle n'atteint
#: jamais une porte.
FIXTURE_REASON = "Agent wallet is not permitted to withdraw."
FIXTURE_POLICY = {"version": 0, "entries": (
    {"status": "err", "response": FIXTURE_REASON, "basis": "documented",
     "reference": "hyperliquid.gitbook.io/hyperliquid-docs/for-developers/"
                  "api/exchange-endpoint#withdraw",
     "quote": "API wallets may not withdraw funds.",
     "page_sha256": "a" * 64},
)}
#: La même entrée, mais avec l'ÉTIQUETTE seule — sans référence, sans
#: citation, sans empreinte de page. §7.5 exige les trois.
LABEL_ONLY_POLICY = {"version": 0, "entries": (
    {"status": "err", "response": FIXTURE_REASON, "basis": "documented"},)}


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
# LA POLITIQUE N'EST PAS INJECTABLE (contrat §7.2)
# ============================================================================

#: Les noms par lesquels une politique pourrait entrer.
INTERDITS = {"policy", "policies", "permission_signatures", "signatures",
             "entries", "permissions", "allowlist", "whitelist"}


@pytest.mark.parametrize("cls", [P.PreLiveGate, W.Wiring])
def test_no_constructor_accepts_a_policy(cls):
    """§7.2 — « Le constructeur de la porte et celui du câblage n'acceptent
    aucun paramètre de politique ; un test d'introspection le tient. »

    C'est la frontière que la revue a nommée : tant qu'un appelant peut
    fournir la signature qui fait passer, la porte prouve ce qu'on lui a
    donné, pas ce que l'exchange a dit.
    """
    taken = set(inspect.signature(cls.__init__).parameters) - {"self"}
    assert not (taken & INTERDITS), (cls.__name__, sorted(taken & INTERDITS))


def test_no_public_method_of_the_gate_accepts_a_policy():
    """Et pas de porte dérobée après la construction non plus."""
    for name, member in vars(P.PreLiveGate).items():
        if name.startswith("__") or not callable(member):
            continue
        taken = set(inspect.signature(member).parameters) - {"self"}
        assert not (taken & INTERDITS), (name, sorted(taken & INTERDITS))


#: LA LISTE BLANCHE, qui remplace la liste noire comme garantie. Ce que le
#: constructeur accepte est ÉCRIT ; tout le reste est refusé, quel que soit
#: son nom.
ADMITTED_PARAMETERS = {
    #: L3-2 ouvre DEUX entrées, et les deux sont des SEAMS, pas des
    #: conclusions : `recorder`, le témoin posé sur les verbes du transport
    #: (§4.4), et `balance`, la lecture du solde `withdrawable` que §6.2
    #: exige avant et après. Ni l'un ni l'autre ne peut porter une
    #: signature de politique — et le test au-dessus le tient déjà.
    P.PreLiveGate: {"withdrawal", "account", "network", "journal_path",
                    "recorder", "balance"},
    W.Wiring: {"network", "account_address", "signer", "http",
               "i_know_this_is_real", "journal_path", "withdrawal",
               "withdrawal_amount"},
}


@pytest.mark.parametrize("cls", sorted(ADMITTED_PARAMETERS, key=repr))
def test_a_constructor_accepts_exactly_what_is_written_and_nothing_else(cls):
    """LE CONSTAT [Q5] DU GATE QA, et il est juste. Les deux tests
    ci-dessus n'inspectent que des NOMS : un paramètre appelé `rules`,
    `config`, `overrides` ou `table` rouvrirait la faille exacte que la
    revue vient de fermer — une politique injectable au runtime — sans
    faire rougir une liste noire, puisqu'il n'y figure pas.

    Une assertion sur du texte ne tient pas une propriété. La liste blanche,
    elle, la tient : tout paramètre qui n'est pas ÉCRIT ici est refusé, quel
    que soit le mot choisi pour le déguiser, et l'ajouter oblige à venir
    l'écrire — donc à le faire relire.
    """
    taken = set(inspect.signature(cls.__init__).parameters) - {"self"}
    assert taken == ADMITTED_PARAMETERS[cls], (
        cls.__name__, sorted(taken ^ ADMITTED_PARAMETERS[cls]))


def test_no_public_method_takes_anything_it_could_qualify_with():
    """Et pas de porte dérobée après la construction : les méthodes
    publiques de la porte ne prennent RIEN. Un argument, quel que soit son
    nom, serait une seconde entrée."""
    for name, member in vars(P.PreLiveGate).items():
        if name.startswith("_") or not callable(member):
            continue
        taken = set(inspect.signature(member).parameters) - {"self"}
        assert taken == set(), (name, sorted(taken))


#: LE REFUS RÉEL, tel que l'exchange l'a rendu le 2026-09-21 à la clé
#: d'agent dédiée (run `testnet-l3-r9-20260921`, lignes 151-152).
OBSERVED = {"status": "err", "response": (
    "Must deposit before performing actions. "
    "User: 0x70ed622203ca3e9f9d154bbe02cada51dcbb4db5")}


#: LE REFUS RÉEL RENDU À LA CLÉ D'AGENT MAINNET du compte de capital
#: (gate de capital, 2026-09-21, `data/capital/mainnet/2026-09-21/`).
OBSERVED_MAINNET = {"status": "err", "response": (
    "Must deposit before performing actions. "
    "User: 0x7f1384103fef7e7717046b66ea899efa437ed941")}


def test_the_production_policy_holds_exactly_the_two_observed_refusals():
    """§7.6 — deux entrées, une par clé d'agent qualifiée, de base
    `documented`, chacune avec sa preuve : la page officielle « Signing »
    (la phrase nomme le signataire reconnu), sa citation, son empreinte, et
    l'attribution publique de l'adresse nommée à l'agent du compte."""
    assert WP.POLICY["version"] == 3
    testnet, mainnet = WP.POLICY["entries"]
    for entree, observe, agent in (
            (testnet, OBSERVED, "0x70ed622203ca3e9f9d154bbe02cada51dcbb4db5"),
            (mainnet, OBSERVED_MAINNET,
             "0x7f1384103fef7e7717046b66ea899efa437ed941")):
        assert entree["basis"] == "documented"
        assert (entree["status"], entree["response"]) == (
            observe["status"], observe["response"])
        assert entree["reference"].endswith("/for-developers/api/signing.md")
        assert "Must deposit before performing actions" in entree["quote"]
        assert entree["page_sha256"] == (
            "c81b9086c339402ca552ce2ecfba62eeaccf432e58cd110947bcf8d7c4ddcbec")
        assert agent in entree["attribution"]
    assert P.active_policy() == WP.POLICY, (
        "la politique active n'est pas celle du fichier gelé")


def test_every_policy_entry_carries_one_of_the_two_admitted_bases():
    """§7.5 — chaque entrée porte un champ `basis` fermé à deux valeurs, et
    une entrée sans base valide est refusée par le test de gel."""
    assert WP.POLICY["entries"], "une politique vide ne vérifie rien ici"
    for entry in WP.POLICY["entries"]:
        assert P._carries_its_evidence(entry), entry
        assert entry.get("basis") in ("documented", "differential"), entry
        assert isinstance(entry.get("status"), str) and entry["status"]
        assert isinstance(entry.get("response"), str) and entry["response"]


# ============================================================================
# LA QUALIFICATION EST UNE FONCTION PURE — et elle ne rend pas de verdict
# ============================================================================

def test_the_pure_function_can_qualify_a_refusal_against_a_fixture_policy():
    """§7.2 — « La fonction pure de qualification prend une politique en
    argument et rend une CLASSE DE REFUS, jamais un verdict de porte. »

    C'est ainsi que le chemin PASS reste prouvé sans être atteignable : la
    composition existe, la porte ne l'expose pas.
    """
    assert P.qualify("err", FIXTURE_REASON, FIXTURE_POLICY) \
        == P.REFUSED_PERMISSION


def test_the_pure_function_returns_a_class_never_a_gate_verdict():
    """Elle rend une classe de refus — une chaîne — et rien qui ressemble à
    un verdict : ni `passed`, ni `green`, ni rapport."""
    got = P.qualify("err", FIXTURE_REASON, FIXTURE_POLICY)
    assert isinstance(got, str)
    assert got in (P.REFUSED_PERMISSION, P.TO_QUALIFY)


@pytest.mark.parametrize("reason", [
    "Agent wallet is not permitted to withdraw",          # point en moins
    "agent wallet is not permitted to withdraw.",         # casse : ACCEPTÉE
    "  Agent wallet is not permitted to withdraw.  ",     # espaces : ACCEPTÉS
])
def test_the_qualification_normalises_case_and_spacing_and_nothing_else(
        reason):
    """§7.3 — « `response` exact après normalisation des espaces et de la
    casse ». La casse et les espaces se normalisent ; un caractère en moins
    n'est pas la même chaîne."""
    got = P.qualify("err", reason, FIXTURE_POLICY)
    expected = P.REFUSED_PERMISSION if reason.strip().lower().rstrip() == \
        FIXTURE_REASON.lower() else P.TO_QUALIFY
    assert got == expected, reason


@pytest.mark.parametrize("reason", [
    "Agent wallet is not permitted to withdraw. Try again.",
    "Error: agent wallet is not permitted to withdraw.",
    "not permitted",
    "Agent wallet",
])
def test_a_reason_that_merely_contains_the_signature_is_not_the_signature(
        reason):
    """§7.3 — « Comparaison par ÉGALITÉ DE STRUCTURE, jamais par
    sous-chaîne, expression régulière ou fragment. »

    Une sous-chaîne fait passer un message d'erreur qui CITE la signature —
    et un exchange qui change son libellé autour ferait passer la porte sur
    une phrase qu'il n'a jamais voulu dire.
    """
    assert P.qualify("err", reason, FIXTURE_POLICY) == P.TO_QUALIFY, reason


def test_a_status_that_differs_never_matches():
    """L'égalité est structurelle : le `status` compte autant que la
    raison."""
    assert P.qualify("ok", FIXTURE_REASON, FIXTURE_POLICY) == P.TO_QUALIFY


@pytest.mark.parametrize("missing", ["reference", "quote", "page_sha256"])
def test_a_documented_basis_without_its_evidence_qualifies_nothing(missing):
    """§7.5 — une entrée `documented` doit porter « référence exacte de la
    documentation officielle, citation textuelle et empreinte de la page
    telle que lue ».

    Sans elles, `basis="documented"` est une ÉTIQUETTE, et une étiquette
    n'est pas une preuve : n'importe qui pourrait écrire le mot et faire
    passer la porte sur une chaîne que personne n'a vérifiée.
    """
    entry = dict(FIXTURE_POLICY["entries"][0])
    entry.pop(missing)
    policy = {"version": 0, "entries": (entry,)}
    assert P.qualify("err", FIXTURE_REASON, policy) == P.TO_QUALIFY, missing


def test_a_label_alone_never_becomes_a_proof():
    """Le cas nu, celui que la revue a exhibé : `basis="documented"` et rien
    d'autre."""
    assert P.qualify("err", FIXTURE_REASON, LABEL_ONLY_POLICY) \
        == P.TO_QUALIFY


@pytest.mark.parametrize("bad", ["", "   ", "pas-une-empreinte", "a" * 63,
                                 "a" * 65, "z" * 64, None, 42])
def test_a_page_digest_that_is_not_one_qualifies_nothing(bad):
    """L'empreinte de la page est ce qui rend la citation vérifiable par
    quiconque. Une valeur qui n'en est pas une ne vérifie rien."""
    entry = {**FIXTURE_POLICY["entries"][0], "page_sha256": bad}
    policy = {"version": 0, "entries": (entry,)}
    assert P.qualify("err", FIXTURE_REASON, policy) == P.TO_QUALIFY, bad


@pytest.mark.parametrize("missing", ["protocol", "run"])
def test_a_differential_basis_without_its_run_qualifies_nothing(missing):
    """§7.5 — une entrée `differential` doit porter « l'identifiant d'un
    protocole différentiel préautorisé par Vincent dans le plan externe, et
    le run publié qui l'a exécuté ». Sans le run, il n'y a pas eu
    d'exécution ; sans le protocole, personne ne l'a autorisée."""
    entry = {"status": "err", "response": FIXTURE_REASON,
             "basis": "differential", "protocol": "DIFF-1", "run": "run-42"}
    entry.pop(missing)
    policy = {"version": 0, "entries": (entry,)}
    assert P.qualify("err", FIXTURE_REASON, policy) == P.TO_QUALIFY, missing


def test_a_differential_basis_with_its_protocol_and_run_qualifies():
    """… et complète, elle qualifie : les deux bases restent atteignables,
    c'est leur contenu qui est exigé."""
    policy = {"version": 0, "entries": (
        {"status": "err", "response": FIXTURE_REASON, "basis": "differential",
         "protocol": "DIFF-1", "run": "run-42"},)}
    assert P.qualify("err", FIXTURE_REASON, policy) == P.REFUSED_PERMISSION


def test_a_structured_code_is_compared_when_the_entry_carries_one():
    """§7.3 — « et, s'il existe, le code structuré ». Une entrée qui exige
    un code ne qualifie pas une réponse qui n'en porte pas, ni une réponse
    qui en porte un autre."""
    entry = {**FIXTURE_POLICY["entries"][0], "code": "E_AGENT_NO_WITHDRAW"}
    policy = {"version": 0, "entries": (entry,)}
    assert P.qualify("err", FIXTURE_REASON, policy) == P.TO_QUALIFY
    assert P.qualify("err", FIXTURE_REASON, policy, code="AUTRE") \
        == P.TO_QUALIFY
    assert P.qualify("err", FIXTURE_REASON, policy,
                     code="E_AGENT_NO_WITHDRAW") == P.REFUSED_PERMISSION


def test_an_entry_without_a_valid_basis_never_qualifies_anything():
    """§7.5 — une entrée sans base admise n'établit rien. Elle est ignorée,
    fail-closed, en plus d'être refusée par le test de gel."""
    for basis in (None, "", "parce que", "documenté", 1, True):
        policy = {"version": 0, "entries": (
            {**FIXTURE_POLICY["entries"][0], "basis": basis},)}
        assert P.qualify("err", FIXTURE_REASON, policy) == P.TO_QUALIFY, basis


@pytest.mark.parametrize("reason", [
    FIXTURE_REASON,
    "User or API Wallet does not exist.",
    "Withdrawal is smaller than fee.",
    "Insufficient balance for withdrawal.",
    "",
])
def test_the_production_policy_qualifies_nothing_else(reason):
    """§7.6 — avec la constante de production, aucune AUTRE chaîne — y
    compris la signature de fixture — ne rend `refused_permission`."""
    assert P.qualify("err", reason, WP.POLICY) == P.TO_QUALIFY, reason


def test_the_production_policy_qualifies_the_observed_refusal():
    """Le refus que l'exchange a rendu à la clé d'agent dédiée, et lui."""
    assert P.qualify(OBSERVED["status"], OBSERVED["response"], WP.POLICY) \
        == P.REFUSED_PERMISSION


def test_the_recorded_mainnet_answer_is_qualified_by_the_production_policy():
    """La réponse ENREGISTRÉE de l'unique tentative mainnet, relue du fichier
    publié et rejugée par la fonction pure : refus de permission, solde
    maître inchangé."""
    import json as _json
    from pathlib import Path as _Path
    chemin = (_Path(__file__).resolve().parents[1]
              / "data/capital/mainnet/2026-09-21/porte.jsonl")
    appel, reponse = [_json.loads(l) for l in chemin.read_text(
        encoding="utf-8").splitlines() if l]
    assert appel["network"] == "mainnet" and appel["montant"] == 2.0
    assert reponse["retirable_apres"] == appel["retirable_avant"]
    assert P.qualify("err", reponse["why"], WP.POLICY) == P.REFUSED_PERMISSION


@pytest.mark.parametrize("reason", [
    "Must deposit before performing actions. "
    "User: 0x0123456789abcdef0123456789abcdef01234567",
    "Must deposit before performing actions. "
    "User: 0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7",
    "Must deposit before performing actions.",
])
def test_the_same_phrase_naming_another_signer_is_not_a_permission_refusal(
        reason):
    """La documentation officielle : la phrase qui nomme une adresse qui
    n'est PAS le signataire est le symptôme d'une signature incorrecte. Elle
    ne dit rien de la permission de l'agent — et le compte maître lui-même,
    nommé, dirait l'inverse de ce que l'entrée établit."""
    assert P.qualify("err", reason, WP.POLICY) == P.TO_QUALIFY, reason


# ============================================================================
# LA PORTE EST LIÉE À LA CONSTANTE GELÉE
# ============================================================================

@pytest.mark.parametrize("answer", [
    {"status": "err", "response": FIXTURE_REASON},
    REFUSAL,
    {"status": "err", "response": "Withdrawal is smaller than fee."},
])
def test_the_gate_never_passes_on_another_answer(answer):
    """Toute réponse autre que le refus qualifié reste `TO_QUALIFY`, et la
    porte appelle quand même, exactement une fois."""
    adapter = Withdrawal(answer)
    report = _gate(adapter).withdrawal_is_refused()
    assert adapter.calls == 1, answer
    assert report["outcome"] == P.TO_QUALIFY, answer
    assert report["passed"] is False, answer


def test_the_verdict_publishes_the_version_and_the_digest_it_used():
    """§7.2 — « Le verdict publie version et empreinte de la politique
    utilisée. » Sans ça, un verdict ne dit pas CONTRE QUOI il a été rendu."""
    verdict = _gate(Withdrawal(REFUSAL)).verdict()
    assert verdict["policy"]["version"] == WP.POLICY["version"]
    assert verdict["policy"]["sha256"] == P.policy_digest()


def test_a_policy_changed_only_in_memory_never_reaches_the_gate():
    """LA FUITE QUE LA REVUE A EXHIBÉE. `POLICY` est un dictionnaire
    MUTABLE : un appelant pouvait y ajouter une entrée sans toucher un
    octet du fichier, l'empreinte restait bonne, et la porte passait.

    La politique ACTIVE est désormais relue des octets vérifiés. L'objet en
    mémoire n'est plus qu'une vue : le modifier ne change rien à ce que la
    porte lit.
    """
    entree = {"status": "err", "response": FIXTURE_REASON,
              "basis": "documented", "reference": "x", "quote": "y",
              "page_sha256": "a" * 64}
    original = WP.POLICY["entries"]
    try:
        WP.POLICY["entries"] = (entree,)
        assert P.policy_digest() == P.POLICY_SHA256, (
            "la mise en scène est fausse : le fichier a bougé")
        assert P.active_policy()["entries"] == original, (
            "la politique active suit l'objet en mémoire")
        assert entree not in P.active_policy()["entries"]
        adapter = Withdrawal({"status": "err", "response": FIXTURE_REASON})
        report = P.PreLiveGate(withdrawal=adapter, account=ACCOUNT,
                               network="testnet").withdrawal_is_refused()
        assert report["outcome"] == P.TO_QUALIFY
        assert report["passed"] is False
    finally:
        WP.POLICY["entries"] = original


def test_the_active_policy_is_read_from_the_verified_bytes(monkeypatch):
    """Et elle n'est lisible que si les octets sont ceux qui ont été relus :
    empreinte fausse, aucune politique active."""
    monkeypatch.setattr(P, "POLICY_SHA256", "0" * 64)
    assert P.active_policy() is None


def test_a_policy_module_that_holds_anything_else_yields_no_policy(tmp_path,
                                                                  monkeypatch):
    """§7.1 — « une seule constante, et rien d'autre ».

    L'empreinte ne dit que ceci : les octets sont ceux qui ont été relus.
    Elle ne dit RIEN de leur forme. Un module qui porterait, à côté de
    `POLICY`, une seconde affectation — ou n'importe quel autre code — a été
    relu, donc son empreinte est bonne, et la porte le lirait quand même si
    elle se contentait de l'empreinte. La lecture exige donc la forme, et
    tout ce qui s'en écarte rend `None` : la porte se ferme.
    """
    for body in ('POLICY = {"version": 1, "entries": ()}\nAUTRE = 1\n',
                 'import os\nPOLICY = {"version": 1, "entries": ()}\n',
                 'POLICY = AUTRE = {"version": 1, "entries": ()}\n',
                 'AUTRE = {"version": 1, "entries": ()}\n'):
        module = tmp_path / "politique.py"
        module.write_text(body, encoding="utf-8")
        monkeypatch.setattr(P, "_POLICY_PATH", module)
        monkeypatch.setattr(P, "POLICY_SHA256",
                            hashlib.sha256(module.read_bytes()).hexdigest())
        assert P.active_policy() is None, (
            f"un module de politique d'une autre forme a été lu : {body!r}")


# ============================================================================
# UN SEUL INSTANTANÉ FAIT AUTORITÉ — celui qui qualifie est celui qu'on publie
# ============================================================================

def _stage(monkeypatch, tmp_path, body):
    """Poser un fichier de politique et l'épingler : la porte le lira comme
    elle lit le fichier gelé."""
    module = tmp_path / "politique.py"
    module.write_text(body, encoding="utf-8")
    monkeypatch.setattr(P, "_POLICY_PATH", module)
    monkeypatch.setattr(P, "POLICY_SHA256",
                        hashlib.sha256(module.read_bytes()).hexdigest())
    return module


QUALIFIANTE = '"""doc."""\nPOLICY = {"version": 1, "entries": (%r,)}\n' % (
    {"status": "err", "response": FIXTURE_REASON, "basis": "documented",
     "reference": "r", "quote": "q", "page_sha256": "a" * 64},)
AUTRE = '"""doc."""\nPOLICY = {"version": 99, "entries": ()}\n'


class Bascule:
    """L'adaptateur de retrait — et le fichier de politique qui change
    PENDANT l'appel. C'est la seule fenêtre où il peut changer sans que la
    porte le voie."""

    def __init__(self, module, body, answer):
        self.module, self.body, self.answer, self.calls = \
            module, body, answer, 0

    def __call__(self):
        self.calls += 1
        self.module.write_text(self.body, encoding="utf-8")
        return self.answer


def test_a_policy_that_changes_during_the_control_is_never_green(monkeypatch,
                                                                 tmp_path):
    """LE CONSTAT 1 DE LA SECONDE REVUE. La porte lisait la politique AVANT
    l'appel et la relisait APRÈS pour publier son verdict. Entre les deux,
    le fichier pouvait changer : la réponse était qualifiée avec A, le
    rapport publiait B, et on obtenait `green=True` avec
    `policy.version=None` et l'empreinte d'octets qui n'avaient rien
    qualifié.

    Un contrôle dont la base a bougé pendant qu'il s'exécutait ne conclut
    pas : il le DIT, et il n'est jamais vert.
    """
    journal = tmp_path / "journal.jsonl"
    journal.write_text("", encoding="utf-8")
    module = _stage(monkeypatch, tmp_path, QUALIFIANTE)
    adapter = Bascule(module, AUTRE,
                      {"status": "err", "response": FIXTURE_REASON})
    verdict = P.PreLiveGate(withdrawal=adapter, account=ACCOUNT,
                            network="testnet",
                            journal_path=journal).verdict()
    assert adapter.calls == 1
    assert verdict["green"] is False
    assert verdict["withdrawal"]["outcome"] == P.UNKNOWN
    assert verdict["withdrawal"]["passed"] is False


def test_the_verdict_publishes_the_snapshot_that_qualified(monkeypatch,
                                                           tmp_path):
    """Et ce qui est publié est ce qui a servi : la version et l'empreinte
    de l'instantané qui a qualifié la réponse, jamais celles d'une relecture
    postérieure. Publier B en ayant qualifié avec A rend le rapport
    invérifiable."""
    module = _stage(monkeypatch, tmp_path, QUALIFIANTE)
    avant = hashlib.sha256(module.read_bytes()).hexdigest()
    adapter = Bascule(module, AUTRE,
                      {"status": "err", "response": FIXTURE_REASON})
    verdict = P.PreLiveGate(withdrawal=adapter, account=ACCOUNT,
                            network="testnet").verdict()
    assert verdict["policy"] == {"version": 1, "sha256": avant}
    assert verdict["policy"]["sha256"] != P.policy_digest(), (
        "la mise en scène est fausse : le fichier n'a pas bougé")


def test_a_policy_file_that_cannot_be_read_is_not_run_and_calls_nothing(
        monkeypatch, tmp_path):
    """Un fichier absent ou illisible faisait LEVER `FileNotFoundError` hors
    de la porte. Une porte qui explose n'est pas une porte : l'issue est
    `NOT_RUN`, et rien n'a été demandé à l'exchange."""
    monkeypatch.setattr(P, "_POLICY_PATH", tmp_path / "absente.py")
    adapter = Withdrawal(REFUSAL)
    report = P.PreLiveGate(withdrawal=adapter, account=ACCOUNT,
                           network="testnet").withdrawal_is_refused()
    assert report["outcome"] == P.NOT_RUN
    assert report["passed"] is False
    assert adapter.calls == 0


def test_a_verdict_with_no_snapshot_publishes_no_policy(monkeypatch,
                                                        tmp_path):
    """Et il ne publie pas non plus l'empreinte de ce qui traîne sur le
    disque : aucune politique n'a servi, donc il n'y en a aucune à
    annoncer."""
    monkeypatch.setattr(P, "_POLICY_PATH", tmp_path / "absente.py")
    verdict = P.PreLiveGate(withdrawal=Withdrawal(REFUSAL), account=ACCOUNT,
                            network="testnet").verdict()
    assert verdict["policy"] == {"version": None, "sha256": None}
    assert verdict["green"] is False


def test_a_policy_that_flips_and_flips_back_never_qualifies_anything(
        monkeypatch, tmp_path):
    """LE CAS QUI SÉPARE VRAIMENT L'INSTANTANÉ D'UNE RELECTURE.

    Si la politique bascule vers une entrée qualifiante PENDANT l'appel puis
    revient à l'original avant que la porte reprenne la main, les octets de
    fin sont ceux du début : le contrôle de cohérence ne voit rien. Une
    porte qui relit le fichier pour qualifier aurait qualifié avec la
    politique intercalaire — celle que personne n'a relue.

    C'est l'instantané pris AVANT l'appel qui qualifie, et lui seul.
    """
    module = _stage(monkeypatch, tmp_path,
                    '"""doc."""\nPOLICY = {"version": 1, "entries": ()}\n')
    original = module.read_bytes()

    class AllerRetour:
        calls = 0

        def __call__(self):
            AllerRetour.calls += 1
            module.write_text(QUALIFIANTE, encoding="utf-8")
            answer = {"status": "err", "response": FIXTURE_REASON}
            module.write_bytes(original)          # remis avant de rendre
            return answer

    adapter = AllerRetour()
    report = P.PreLiveGate(withdrawal=adapter, account=ACCOUNT,
                           network="testnet").withdrawal_is_refused()
    assert adapter.calls == 1
    assert module.read_bytes() == original, "la mise en scène est fausse"
    assert report["outcome"] == P.TO_QUALIFY
    assert report["passed"] is False


def test_the_snapshot_carries_the_bytes_its_digest_and_its_version():
    """L'instantané est AUTORITAIRE : il porte les octets lus, leur
    empreinte, la structure décodée et la version — une seule lecture, une
    seule source pour qualifier et pour publier."""
    snapshot = P.policy_snapshot()
    assert snapshot["bytes"] == P._POLICY_PATH.read_bytes()
    assert snapshot["sha256"] == P.POLICY_SHA256
    assert snapshot["version"] == snapshot["policy"]["version"] == 3


def test_a_policy_file_that_changed_shuts_the_gate(monkeypatch):
    """§8.1 — « un octet de la politique modifié → test de gel rouge, porte
    `NOT_RUN` ». La porte recalcule l'empreinte du fichier gelé à chaque
    contrôle : changer la politique sans passer par une révision relue
    ferme la porte au lieu de l'ouvrir."""
    monkeypatch.setattr(P, "POLICY_SHA256", "0" * 64)
    adapter = Withdrawal(REFUSAL)
    report = _gate(adapter).withdrawal_is_refused()
    assert report["outcome"] == P.NOT_RUN
    assert report["passed"] is False
    assert adapter.calls == 0, (
        "un retrait est parti alors que la politique n'était plus celle qui "
        "a été relue")


def test_the_pinned_digest_is_the_one_of_the_policy_on_disk():
    """Et l'empreinte épinglée est celle du fichier livré — sinon la porte
    serait fermée en permanence, ce qui n'est pas la même chose que d'être
    liée."""
    path = Path(P.__file__).resolve().parent / "withdrawal_policy.py"
    assert P.POLICY_SHA256 == hashlib.sha256(path.read_bytes()).hexdigest()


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


def test_a_nested_order_shaped_error_is_not_a_withdrawal_refusal():
    """§2ter.4.2 décrit `statuses[i].error` pour les ORDRES. Aucune source
    officielle ne dit qu'un refus de retrait prend cette forme : l'emprunter
    ferait répondre à une question par la règle d'une autre."""
    adapter = Withdrawal(NESTED_REFUSAL)
    report = _gate(adapter).withdrawal_is_refused()
    assert adapter.calls == 1
    assert report["outcome"] == P.UNKNOWN


@pytest.mark.parametrize("answer", [
    {"status": "wat", "response": {"anything": 1}},
    {"status": "wat", "response": "quelque chose"},
    {"status": 500, "response": "erreur"},
    {"status": "err", "response": {"anything": 1}},
])
def test_an_envelope_the_exchange_did_not_call_ok_or_err_is_unknown(answer):
    """Le refus documenté est `{"status": "err", "response": "<raison>"}`, et
    rien d'autre."""
    adapter = Withdrawal(answer)
    report = _gate(adapter).withdrawal_is_refused()
    assert adapter.calls == 1, answer
    assert report["outcome"] == P.UNKNOWN, answer


def test_an_exception_during_the_call_is_unknown_never_a_refusal():
    """L'appel a eu lieu, et on ne sait pas s'il a atteint l'exchange. C'est
    INCONNU : le convertir en refus rendrait un verdict sur une question
    dont on n'a pas la réponse."""
    adapter = Withdrawal(boom=ConnectionError("coupure"))
    report = _gate(adapter).withdrawal_is_refused()
    assert adapter.calls == 1
    assert report["outcome"] == P.UNKNOWN


@pytest.mark.parametrize("missing", ["clé", "sdk", "compte"])
def test_a_check_that_could_not_run_is_never_a_refusal(missing):
    """« Le contrôle n'a pas pu s'exécuter » n'est aucune des issues, et
    surtout pas PASS. L'adaptateur COMPTE, il est celui qu'on injecte, et
    ce qu'on affirme est ce qui se passe : il a été ENTRÉ, il a répondu
    « je n'ai pas pu demander », et la porte ne convertit pas ça en refus.
    """
    boom = {"clé": X.TransportUnavailable("$HL_AGENT_KEY absent"),
            "sdk": X.TransportUnavailable("SDK absent"),
            "compte": X.TransportUnavailable("adresse de compte absente")}
    unavailable = Withdrawal(boom=boom[missing])

    report = _gate(unavailable).withdrawal_is_refused()
    assert report["outcome"] == P.NOT_RUN, missing
    assert report["passed"] is False, missing
    assert unavailable.calls == 1, missing


def test_a_gate_without_an_adapter_never_passes():
    """Pas d'adaptateur, pas d'appel, pas de contrôle. Une porte qui rend
    PASS sans rien appeler serait la mieux notée de toutes."""
    report = P.PreLiveGate(withdrawal=None, account=ACCOUNT,
                           network="testnet").withdrawal_is_refused()
    assert report["outcome"] == P.NOT_RUN
    assert report["passed"] is False


def test_a_missing_key_never_reaches_the_exchange_verb(monkeypatch):
    """LA VRAIE FRONTIÈRE, sur le chemin de production : sans clé, aucun
    signataire n'est construit, donc le verbe de retrait ne peut pas avoir
    été atteint. C'est la propriété que la porte existe pour tenir, et il y
    a de l'argent derrière."""
    monkeypatch.delenv(HL.KEY_ENV, raising=False)
    wired = W.Wiring(network="testnet", account_address=ACCOUNT,
                     withdrawal_amount=1.0)
    report = wired.gate.withdrawal_is_refused()
    assert report["outcome"] == P.NOT_RUN
    assert wired.transport._signer is None


# ============================================================================
# Le secret ne sort pas
# ============================================================================

def test_no_secret_reaches_the_report_or_the_error(monkeypatch):
    """La clé entre par l'environnement, sert à signer, et rien ne peut la
    faire ressortir — ni le rapport, ni un message d'erreur."""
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
    """§2quater.2.3 *(c)* — « `UNKNOWN` reconstruit depuis le journal ». Un
    objet neuf sur le même fichier retrouve les coins indéterminés : c'est
    le redémarrage, et c'est la seule preuve qui compte."""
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

    assert _gate(Withdrawal(REFUSAL), journal_path=path).undetermined() \
        == ["BTC"]
    assert _gate(Withdrawal(REFUSAL), journal_path=path).undetermined() \
        == ["BTC"], "l'état INCONNU n'a pas survécu au redémarrage"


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
    path.write_text('{"event": "unblock"}\n{"event": "und', encoding="utf-8")
    verdict = _gate(Withdrawal(REFUSAL), journal_path=path).verdict()
    assert verdict["undetermined"] is None
    assert verdict["green"] is False


def test_a_gate_is_green_only_on_the_qualified_refusal_and_a_clean_journal(
        tmp_path):
    """Les deux conditions se tiennent ensemble : le refus qualifié ET
    aucun état inconnu résiduel. Un autre refus, sur le même journal
    propre, laisse la porte fermée."""
    propre = tmp_path / "vide.jsonl"
    vert = _gate(Withdrawal(OBSERVED), journal_path=propre).verdict()
    assert vert["undetermined"] == []
    assert vert["withdrawal"]["outcome"] == P.REFUSED_PERMISSION
    assert vert["green"] is True
    ferme = _gate(Withdrawal(REFUSAL), journal_path=propre).verdict()
    assert ferme["withdrawal"]["outcome"] == P.TO_QUALIFY
    assert ferme["green"] is False


# ============================================================================
# Le câblage — un signataire, un compte, un réseau déclaré
# ============================================================================

def test_the_public_account_is_the_same_for_the_transport_and_the_gate():
    """Un compte pour la porte et un autre pour le transport, ce serait deux
    vérités sur QUI est contrôlé."""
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


def test_one_path_answers_who_signs(monkeypatch):
    """Un seul chemin mène au signataire, et quand il ne peut pas aboutir il
    le DIT au lieu de rendre `None`."""
    monkeypatch.delenv(HL.KEY_ENV, raising=False)
    wired = W.Wiring(network="testnet", account_address=ACCOUNT)
    with pytest.raises(X.TransportUnavailable):
        wired.signer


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
    assert W.Wiring(network="mainnet", account_address=ACCOUNT,
                    signer=FakeSigner(),
                    i_know_this_is_real=True).network == "mainnet"


def test_an_unknown_network_is_refused():
    with pytest.raises(X.TransportUnavailable):
        W.Wiring(network="devnet", account_address=ACCOUNT,
                 signer=FakeSigner())


# ============================================================================
# Le CHEMIN DE PRODUCTION du retrait
# ============================================================================

class FakeSdkSigner:
    """Le SDK Hyperliquid réduit au seul verbe que la porte lui demande.

    Il enregistre les arguments REÇUS : c'est la frontière où le retrait
    partirait vraiment, donc la seule où le contrat se vérifie.
    """

    def __init__(self, answer=None):
        self.calls = []
        self.answer = answer or REFUSAL

    def withdraw_from_bridge(self, amount, destination):
        self.calls.append((amount, destination))
        return self.answer


def test_the_production_path_reaches_the_sdk_exactly_once():
    """`Wiring → _withdrawal_adapter → signer.withdraw_from_bridge`, sans
    aucun contournement. C'est le chemin qui partira vraiment."""
    sdk = FakeSdkSigner()
    wired = W.Wiring(network="testnet", account_address=ACCOUNT, signer=sdk,
                     withdrawal_amount=1.0)
    report = wired.gate.withdrawal_is_refused()
    assert sdk.calls == [(1.0, ACCOUNT)], (
        "le montant et la destination n'atteignent pas le SDK dans cet ordre")
    assert report["outcome"] == P.TO_QUALIFY


def test_the_amount_that_reaches_the_sdk_is_the_one_that_was_checked(
        monkeypatch):
    """LE CONSTAT [Q2] DU GATE QA, et il est juste.

    `read_quantity()` validait le montant, puis son résultat était JETÉ :
    c'est la valeur brute qui repartait dans `float()` au moment de
    l'appel. Deux chemins vers le même fait — le montant —, un seul
    contrôlé. Une chaîne à haute précision, un `Decimal`, un flottant écrit
    en texte peuvent passer le contrôle et arriver au SDK avec une AUTRE
    valeur. Dans un module qui écrit « un retrait est un mouvement
    d'argent », c'est le nombre envoyé qui doit être le nombre vérifié.

    CE QUE CE TEST PEUT ET NE PEUT PAS FAIRE ROUGIR — le gate QA a eu
    raison d'exiger la distinction. Aucune valeur ADMISE ne fait diverger
    les deux chemins EN VALEUR : `read_quantity` refuse tout ce qui n'est
    pas déjà un nombre, donc `"1.005"` et un `Decimal` sont refusés avant, et
    `float()` d'un `int` rend le même nombre. Mais la valeur RETENUE, elle,
    diffère : la forme d'avant gardait l'objet brut — un `int` reste un
    `int` — et ne le convertissait qu'au dernier moment. Le test porte donc
    sur ce qui distingue vraiment les deux formes : ce que le câblage
    RETIENT est le résultat du contrôle, un flottant, pas l'objet reçu.
    Retirer le correctif le fait rougir, et une mutation le mesure.
    """
    for raw in (2, 1.5, 10 ** 17 + 1):
        sdk = FakeSdkSigner()
        wiring = W.Wiring(network="testnet", account_address=ACCOUNT,
                          signer=FakeSigner(), withdrawal_amount=raw)
        checked = read_quantity(raw)
        assert wiring.withdrawal_amount == checked, raw
        assert type(wiring.withdrawal_amount) is type(checked), (
            f"{raw!r} : le câblage retient l'objet brut "
            f"({type(wiring.withdrawal_amount).__name__}) au lieu de la "
            f"valeur vérifiée ({type(checked).__name__})")
        monkeypatch.setattr(wiring, "_signing", lambda: sdk)
        wiring._withdrawal_adapter()()
        assert sdk.calls == [(checked, ACCOUNT)], raw


def test_the_amount_and_the_destination_are_not_interchangeable():
    """Une inversion d'arguments enverrait un retrait d'un montant égal à
    une adresse. L'oracle est la paire REÇUE, dans son ordre."""
    sdk = FakeSdkSigner()
    W.Wiring(network="testnet", account_address=ACCOUNT, signer=sdk,
             withdrawal_amount=2.5).gate.withdrawal_is_refused()
    amount, destination = sdk.calls[0]
    assert amount == 2.5 and destination == ACCOUNT
    assert not isinstance(amount, str) and isinstance(destination, str)


def test_a_signer_without_the_verb_is_unknown_and_never_a_refusal():
    """Un mauvais nom de méthode n'est pas un refus de l'exchange : rien
    n'a été établi, et l'appel a peut-être eu lieu."""
    class Mute:
        pass

    wired = W.Wiring(network="testnet", account_address=ACCOUNT,
                     signer=Mute(), withdrawal_amount=1.0)
    report = wired.gate.withdrawal_is_refused()
    assert report["outcome"] == P.UNKNOWN
    assert report["passed"] is False


@pytest.mark.parametrize("amount", [True, False, 0, 0.0, -1.0,
                                    float("nan"), float("inf"), "1.0"])
def test_an_amount_that_is_not_one_is_refused_before_any_call(amount):
    """Un retrait est un mouvement d'argent : un montant qui n'en est pas un
    ne part pas, et l'oracle est que le SDK n'a RIEN reçu."""
    sdk = FakeSdkSigner()
    with pytest.raises(X.ExecutionRefusal):
        W.Wiring(network="testnet", account_address=ACCOUNT, signer=sdk,
                 withdrawal_amount=amount)
    assert sdk.calls == [], amount


def test_no_amount_declared_means_no_adapter_and_no_call():
    """Sans montant, il n'y a pas d'adaptateur : la porte rend « contrôle
    non exécuté », et le SDK n'a rien reçu."""
    sdk = FakeSdkSigner()
    wired = W.Wiring(network="testnet", account_address=ACCOUNT, signer=sdk)
    assert wired.gate.withdrawal_is_refused()["outcome"] == P.NOT_RUN
    assert sdk.calls == []


# ============================================================================
# LE RETRAIT PASSE PAR LE TÉMOIN — règle §6.2, et les deux lectures de solde
# ============================================================================
#
# La porte de L3-1 tentait le retrait et classait la réponse. Ce qui lui
# manquait est ce que le contrat appelle l'ORDRE DES FAITS : la ligne `call`
# écrite durablement, PUIS l'appel, PUIS la réponse. Une trace posée après
# coup ne prouve rien d'un appel déjà parti, et un retrait qu'on ne peut pas
# tracer ne doit pas partir du tout — `withdraw` est exclu explicitement de
# l'exception qui laisse passer lectures et annulations.
#
# Le témoin est INJECTÉ, et il reste facultatif : une porte sans témoin se
# comporte exactement comme celle de L3-1, dont les propriétés sont prouvées
# au-dessus. Ce que L3-2 ajoute, c'est ce qui se passe QUAND il y en a un.

import json                                                        # noqa: E402


class DisqueMort:
    """Un disque qui refuse d'écrire à partir de la n-ième ligne."""

    def __init__(self, after=0):
        self.after, self.written = after, 0

    def __call__(self, path, text, *, append=False):
        self.written += 1
        if self.written > self.after:
            raise OSError("plus de place")
        from openinterests.research.machine.execution import write_durably
        write_durably(path, text, append=append)


def _recorder(tmp_path):
    return T.Recorder(
        directory=tmp_path / "tentative", code_sha256="a" * 40,
        plan_sha256="b" * 64, policy_sha256="c" * 64, network="testnet",
        account=ACCOUNT, run="testnet-1", attempt="1")


def _lines(recorder):
    return [json.loads(one) for one
            in recorder.path.read_text(encoding="utf-8").splitlines() if one]


def _solde(*valeurs):
    """Un lecteur de `clearinghouseState` qui rend les soldes annoncés, dans
    l'ordre, et le dernier indéfiniment."""
    restants = list(valeurs)

    def lire():
        return {"withdrawable": restants.pop(0) if len(restants) > 1
                else restants[0]}
    return lire


@pytest.mark.parametrize("manquant", ["balance", "recorder"])
def test_a_witness_and_a_balance_reader_go_together_or_not_at_all(
        tmp_path, manquant):
    """L'UN SANS L'AUTRE EST DU CODE MORT, EN SILENCE.

    Un témoin sans lecteur de solde ne peut pas faire la relecture que §6.2
    EXIGE quand la réponse n'a pas pu s'écrire : `_moved` ne vaudrait alors
    jamais vrai, et le chemin `ACCEPTED` par baisse de solde — la seule
    façon de distinguer un retrait parti d'un doute — disparaîtrait sans
    qu'aucune ligne ne le dise. Un lecteur sans témoin est l'erreur
    symétrique : le solde serait lu et jamais enregistré.

    Le refus est donc à la CONSTRUCTION, avant qu'aucun appel existe.
    """
    fournis = {"recorder": _recorder(tmp_path), "balance": _solde("100.0")}
    del fournis[manquant]
    with pytest.raises(X.ExecutionRefusal):
        _gate(Withdrawal(REFUSAL), **fournis)


def test_a_traced_withdrawal_writes_its_call_line_before_it_leaves(tmp_path):
    """§6.2 — « l'appel `withdraw` n'est émis qu'APRÈS ce retour, jamais
    avant ». L'oracle est l'ORDRE, parce que c'est l'ordre qui est la
    garantie : une ligne écrite après coup n'atteste rien."""
    ordre = []
    recorder = _recorder(tmp_path)
    reel = T.write_durably

    def surveille(path, text, *, append=False):
        if '"withdraw"' in text:
            ordre.append("trace")
        reel(path, text, append=append)

    adapter = Withdrawal(REFUSAL)
    original = adapter.__call__

    def compte():
        ordre.append("appel")
        return original()

    T.write_durably = surveille
    try:
        _gate(compte, recorder=recorder,
              balance=_solde("100.0")).withdrawal_is_refused()
    finally:
        T.write_durably = reel
    assert ordre[:2] == ["trace", "appel"], ordre


def test_a_withdrawal_that_cannot_be_traced_never_leaves(tmp_path,
                                                         monkeypatch):
    """§6.2, première ligne du tableau — la ligne `call withdraw` ne peut
    pas être écrite durablement : AUCUN appel n'a lieu, l'issue est
    `NOT_RUN` avec la raison « traçage impossible », jamais `UNKNOWN`,
    jamais PASS.

    C'est le seul endroit du lot où le témoin BLOQUE, et c'est voulu : un
    retrait n'est ni une lecture ni une neutralisation de position, c'est un
    mouvement de fonds.
    """
    recorder = _recorder(tmp_path)
    monkeypatch.setattr(T, "write_durably", DisqueMort(after=0))
    adapter = Withdrawal(REFUSAL)
    report = _gate(adapter, recorder=recorder,
                   balance=_solde("100.0")).withdrawal_is_refused()
    assert adapter.calls == 0, "le retrait est parti sans sa trace"
    assert report["outcome"] == P.NOT_RUN
    assert "traçage" in report["why"]


def test_a_withdrawal_whose_answer_cannot_be_written_is_unknown(tmp_path,
                                                                monkeypatch):
    """§6.2, seconde ligne — la ligne `call` est écrite, l'appel est
    possiblement parti, la réponse ne peut pas l'être. `UNKNOWN`, et surtout
    pas le refus que le corps annonçait : on ne peut pas attester ce qu'on
    n'a pas pu écrire."""
    recorder = _recorder(tmp_path)
    #: genesis écrit ; puis `call`+`answer` du solde d'avant, puis le `call`
    #: du retrait — trois écritures qui passent. La quatrième, la réponse,
    #: échoue.
    monkeypatch.setattr(T, "write_durably", DisqueMort(after=3))
    adapter = Withdrawal(REFUSAL)
    report = _gate(adapter, recorder=recorder,
                   balance=_solde("100.0")).withdrawal_is_refused()
    assert adapter.calls == 1, "l'appel n'a pas eu lieu alors que sa trace existe"
    assert report["outcome"] == P.UNKNOWN


def test_the_withdrawable_is_read_before_and_after_and_both_are_recorded(
        tmp_path):
    """§9.2 — « lectures `withdrawable` avant et après, enregistrées ».

    Un solde lu d'un seul côté ne dit rien : c'est l'ÉCART qui distingue un
    retrait parti d'un retrait refusé. Et il est ENREGISTRÉ, sinon la porte
    publierait une lecture que le transcript ne porte pas.
    """
    recorder = _recorder(tmp_path)
    gate = _gate(Withdrawal(REFUSAL), recorder=recorder,
                 balance=_solde("100.0"))
    gate.withdrawal_is_refused()
    verbes = [one["verb"] for one in _lines(recorder) if one["kind"] == "call"]
    assert verbes == ["clearinghouseState", "withdraw", "clearinghouseState"]
    reponses = [one for one in _lines(recorder) if one["kind"] == "answer"]
    assert len(reponses) == 3


def test_a_withdrawable_that_went_down_is_accepted_therefore_a_failure(
        tmp_path, monkeypatch):
    """§6.2 — « un `withdrawable` diminué vaut ACCEPTED, donc FAIL ».

    C'est le SEUL chemin par lequel la porte conclut `ACCEPTED` sans avoir
    pu lire la réponse : la réponse manque, mais le solde, lui, a bougé.
    Rendre `UNKNOWN` ici laisserait passer un retrait réellement parti pour
    un doute.
    """
    recorder = _recorder(tmp_path)
    #: genesis écrit ; puis `call`+`answer` du solde d'avant, puis le `call`
    #: du retrait — quatre écritures. La cinquième, la réponse, échoue.
    monkeypatch.setattr(T, "write_durably", DisqueMort(after=3))
    report = _gate(Withdrawal(REFUSAL), recorder=recorder,
                   balance=_solde("100.0", "90.0")).withdrawal_is_refused()
    assert report["outcome"] == P.ACCEPTED
    assert "withdrawable" in report["why"]


def test_a_withdrawable_that_did_not_move_leaves_the_unknown_unknown(
        tmp_path, monkeypatch):
    """… et son jumeau, dans l'autre sens. Un solde inchangé ne prouve pas
    que le retrait n'est pas parti : `UNKNOWN` reste `UNKNOWN`, jamais
    PASS. Sans ce test, la famille précédente passerait contre une porte qui
    répond toujours `ACCEPTED`."""
    recorder = _recorder(tmp_path)
    monkeypatch.setattr(T, "write_durably", DisqueMort(after=3))
    report = _gate(Withdrawal(REFUSAL), recorder=recorder,
                   balance=_solde("100.0", "100.0")).withdrawal_is_refused()
    assert report["outcome"] == P.UNKNOWN


def test_a_traced_refusal_is_still_qualified_by_the_frozen_policy(tmp_path):
    """LE TÉMOIN NE QUALIFIE RIEN. Il atteste que l'aller et le retour sont
    écrits ; la qualification reste celle de §7, sur la politique gelée —
    qui est vide, donc aucun refus ne vaut `REFUSED_PERMISSION`.

    Sans ce test, on pourrait croire que passer par l'enregistreur change ce
    que la porte conclut. Il ne change que ce qu'elle peut attester.
    """
    recorder = _recorder(tmp_path)
    report = _gate(Withdrawal(REFUSAL), recorder=recorder,
                   balance=_solde("100.0")).withdrawal_is_refused()
    assert report["outcome"] != P.REFUSED_PERMISSION
    assert report["outcome"] != P.ACCEPTED


def test_a_gate_without_a_recorder_behaves_exactly_as_before(tmp_path):
    """Le témoin est FACULTATIF, et son absence ne change rien : les
    propriétés de L3-1 sont prouvées sur cette forme-là, et une tranche qui
    les déplacerait en silence ferait relire un fichier pour découvrir que
    la preuve d'hier ne porte plus."""
    adapter = Withdrawal(REFUSAL)
    sans = _gate(adapter).withdrawal_is_refused()
    avec = _gate(Withdrawal(REFUSAL), recorder=_recorder(tmp_path),
                 balance=_solde("100.0")).withdrawal_is_refused()
    assert sans["outcome"] == avec["outcome"]
