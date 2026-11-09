"""LE PILOTE DE CAMPAGNE — il exécute, il n'autorise pas, et il se réarme.

Contrat `docs/history/machine/L3-PILOT-CONTRACT.md` ; addendum 1 §2 et §4 ; contrat
de preuve L3 §3.2, §5, §6.2, §6.4.

L'INCERTITUDE QUE CETTE UNITÉ RÉDUIT
--------------------------------------
Une campagne peut-elle être **autorisée, exécutée, arrêtée, réarmée et
rapportée hors ligne** sans fabriquer de preuve, ni posséder elle-même
l'autorité de se désarmer ?

La seconde moitié de la question est la plus importante. Un pilote qui peut
lever son propre coupe-circuit n'a pas de coupe-circuit : il a une
variable. Le désarmement est un acte d'OPÉRATEUR, il vit dans une commande
distincte, et le pilote ne fait que CONSTATER qu'il a eu lieu.

CE QUI EST PROUVÉ, ET CE QUI NE L'EST PAS
-------------------------------------------
**H** — l'orchestration : l'ordre des actes, les lignes, les bornes, les
transitions, les verdicts. **Jamais T** — ce que l'exchange répond. Aucune
clé, aucun `.env`, aucun réseau ; les secrets sont factices et servent de
SENTINELLES : on exige de ne les retrouver nulle part.
"""
from __future__ import annotations

import importlib.util
import json
import socket
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from exchange_double import ExchangeDouble                        # noqa: E402
from openinterests.research.machine import probe as R             # noqa: E402
from openinterests.research.machine import probe_pilot as PL      # noqa: E402
from openinterests.research.machine import prelive             # noqa: E402

#: LA COMMANDE OPÉRATEUR, chargée PAR SON CHEMIN. Elle n'est pas un module
#: de la machine et ne doit pas l'être : c'est ce qui garantit que le
#: pilote ne peut pas l'appeler.
_spec = importlib.util.spec_from_file_location(
    "probe_unblock_sous_test",
    Path(__file__).resolve().parents[1] / "scripts/machine/probe_unblock.py")
OPERATEUR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(OPERATEUR)
from openinterests.research.machine.execution import (            # noqa: E402
    ExecutionRefusal, Journal)

CAND = "M1-C1-V2"
ACCOUNT = "0x00000000000000000000000000000000000000c2"

#: L'ADRESSE PUBLIQUE DE L'AGENT, telle que le signataire l'exposerait.
AGENT = "0x00000000000000000000000000000000000000a9"

#: LA SCÈNE DE COMPTE, DÉCLARÉE — mode standard, agent rattaché au compte
#: de la sonde. La doublure échoue si une scène l'omet : c'est exactement
#: la propriété que la précondition protège, et la fixture ne s'accorde pas
#: ce que le code refuse à l'exchange.
SCENE_DE_COMPTE = {"modes": ("disabled",), "agent_wallet": AGENT,
                   "agent_role": {"role": "agent",
                                  "data": {"user": ACCOUNT}}}


def _scene(**surcharges) -> dict:
    """La scène de compte, plus ce que l'appelant en change. Ce qu'il dit
    l'emporte ; ce qu'il tait est DÉCLARÉ quand même, jamais deviné."""
    return {**SCENE_DE_COMPTE, **surcharges}


#: LES SENTINELLES. Ce ne sont pas des clés : ce sont des chaînes qu'on
#: cherche ensuite dans TOUT ce que l'unité produit. Si l'une réapparaît
#: dans un rapport, une sortie, une exception ou un transcript, c'est qu'un
#: secret réel y réapparaîtrait aussi le jour où il y en aurait un.
FAUSSE_CLE = "SENTINELLE-CLE-0000000000000000000000000000000000000000000000"
FAUX_COMPTE_MAITRE = "SENTINELLE-COMPTE-MAITRE"


def _plant(tree):
    """Un dépôt local propre — l'arbre minimal sur lequel une sonde tourne."""
    common = ["-c", "user.name=t", "-c", "user.email=t@l",
              "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]
    (Path(tree) / "probe.py").write_text("VERSION = 1\n", encoding="utf-8")
    for argv in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "un"]):
        done = subprocess.run(["git", *common, *argv], cwd=str(tree),
                              capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
    return Path(tree)


@pytest.fixture(autouse=True)
def _an_arbitrary_clean_tree(tmp_path_factory, monkeypatch):
    """La sonde refuse de publier un commit quand l'arbre s'écarte de HEAD.
    Les tests tournent donc sur un arbre à eux : sinon leur verdict
    dépendrait de l'état du poste au lieu du code."""
    monkeypatch.setattr(R, "_TREE", _plant(tmp_path_factory.mktemp("arbre")))


def _probe(**kw):
    kw.setdefault("candidate", CAND)
    kw.setdefault("network", "testnet")
    kw.setdefault("account", ACCOUNT)
    return R.Probe(**kw)


#: LA TRACE NOMINALE, PAR SCÉNARIO. Chaque ordre porte la sienne : ce qu'un
#: scénario observe ne dépend pas de ce qu'un autre a fait avant lui. Elle
#: n'affirme RIEN d'Hyperliquid — elle dit ce que chaque scénario a besoin
#: d'observer pour que son prédicat ait un sens.
TRACE = {
    # repose, `open` observé, puis s'annule
    "repos-annule": ["nothing", "nothing"],
    # accusé perdu, index en retard d'une lecture, puis annulé
    "repos-accuse-perdu": ["unknownOid_once", "nothing"],
    # l'`Ioc` s'exécute DANS la réponse ; l'annulation qui suit arrive
    # après l'exécution et l'exchange la refuse — c'est la mesure
    "remplissage-clos": ["nothing", "cancel_answered_error"],
    # C4-concurrence : l'`Ioc` s'exécute dans la réponse, et l'annulation
    # qui suit — sans aucune observation entre les deux — arrive après le
    # fill : l'exchange la refuse. Sa réponse ne conclut rien.
    "concurrence": ["nothing", "cancel_answered_error"],
    "flat": ["nothing"],                    # la sonde de mise à plat
}


def _trace(sonde, par_scenario=None) -> dict:
    """La trace, rattachée aux `cloid` que le plan a produits.

    LE PREMIER SCÉNARIO QUI PORTE UNE IDENTITÉ LUI DONNE SA TRACE, et
    aucun autre ne l'écrase. Plus aucun scénario n'emprunte l'identité
    d'un autre — `BORROWS` est vide —, mais la règle reste : le jour où un
    emprunt reviendrait, la trace de l'emprunteur écraserait celle du
    prêteur, et ce que le prêteur devait exercer ne le serait plus.
    """
    table = TRACE if par_scenario is None else par_scenario
    attachee = {}
    for pas in sonde.plan:
        for intention in pas["intentions"]:
            attachee.setdefault(intention["cloid"],
                                list(table.get(pas["scenario"], [])))
    return attachee


def _autorisation(sonde, tentative="tentative-1", **surcharges) -> dict:
    """L'autorisation telle qu'un opérateur l'écrirait, et rien de plus."""
    document = {
        "run": sonde.run, "network": sonde.network, "account": sonde.account,
        "commit": sonde.commit, "plan_sha256": sonde.plan_sha256,
        "policy_sha256": prelive.policy_digest(),
        "modules_sha256": PL.modules_digest(),
        "window": {"not_before": "2020-01-01T00:00:00Z",
                   "not_after": "2099-01-01T00:00:00Z"},
        "attempt": tentative}
    document.update(surcharges)
    return document


def _events(journal_path) -> list:
    if not Path(journal_path).is_file():
        return []
    return [json.loads(l)["event"] for l
            in Path(journal_path).read_text(encoding="utf-8").splitlines()
            if l]


def _campagne(tmp_path, *, trace=None, autorise=True, ecrit_autorisation=True,
              desarme=True, **pilote):
    """LE MONTAGE COMPLET : sonde, journal désarmé par un OPÉRATEUR,
    autorisation sur disque, doublure, pilote.

    LA TEMPORISATION EST NEUTRALISÉE ICI, et nulle part ailleurs : une
    attente bornée qui dort vraiment ferait durer chaque scénario douze
    secondes. Ce qui est neutralisé, c'est le SOMMEIL — pas l'attente : les
    lectures et leur borne restent celles de la production, et la VALEUR du
    délai est vérifiée par un test dédié.
    """
    pilote.setdefault("pause", lambda _s: None)
    sonde = pilote.pop("probe", None) or _probe()
    journal = tmp_path / "journal.jsonl"
    if desarme:
        OPERATEUR.unblock(journal_path=journal, candidate=sonde.label,
                   run=sonde.run, why="autorisation opérateur d'essai")
    chemin = tmp_path / "autorisation.json"
    if ecrit_autorisation:
        document = pilote.pop("authorization_document", None)
        if document is None:
            document = _autorisation(sonde) if autorise else {"run": "autre"}
        chemin.write_text(json.dumps(document), encoding="utf-8")
    double = pilote.pop("double", None) or ExchangeDouble(
        script=_trace(sonde, trace), **SCENE_DE_COMPTE)
    pilote.setdefault("signer", double)
    pilote.setdefault("http", double)
    pilote.setdefault("withdrawal", _refus_de_permission)
    pilot = PL.Pilot(probe=sonde, authorization=chemin, journal_path=journal,
                     attempt_root=tmp_path / "tentatives", **pilote)
    return {"probe": sonde, "journal": journal, "authorization": chemin,
            "double": double, "pilot": pilot,
            "attempts": tmp_path / "tentatives"}


def _refus_de_permission():
    """L'adaptateur de retrait : il REFUSE, comme un compte sans permission
    de retrait le fait. Aucun retrait réel n'existe dans cette unité."""
    return {"status": "err",
            "response": "User or API Wallet does not exist."}


# ============================================================================
# L'AUTORITÉ — LE PILOTE CONSTATE UN DÉSARMEMENT, IL NE LE PRONONCE PAS
# ============================================================================

def test_the_operator_command_is_the_only_thing_that_writes_unblock(tmp_path):
    """§2 de l'addendum — le désarmement est un acte d'OPÉRATEUR.

    La commande vit hors du pilote, et c'est tout ce qui sépare un
    coupe-circuit d'une variable : un pilote qui peut lever le sien n'en a
    pas.
    """
    journal = tmp_path / "journal.jsonl"
    sonde = _probe()

    ecrit = OPERATEUR.unblock(journal_path=journal, candidate=sonde.label,
                              run=sonde.run,
                              why="autorisation opérateur d'essai")

    lignes = [json.loads(l) for l
              in journal.read_text(encoding="utf-8").splitlines() if l]
    assert [l["event"] for l in lignes] == ["unblock"]
    assert lignes[0]["candidate"] == sonde.label
    assert lignes[0]["run"] == sonde.run
    assert ecrit["event"] == "unblock"


def test_the_pilot_module_never_reaches_the_disarming_verbs(tmp_path):
    """ET LE PILOTE NE LES APPELLE JAMAIS, ce qui se prouve par effet.

    Le chemin nominal complet tourne, et on compte : `Safety.disarm` zéro
    fois, aucune ligne `unblock` écrite par le pilote. Une assertion sur le
    texte du module dirait qu'il ne contient pas un mot ; celle-ci dit
    qu'il ne fait pas la chose.
    """
    from openinterests.research.machine.safety import Safety
    appels = []
    vrai = Safety.disarm

    def _compte(self, why):
        appels.append(why)
        return vrai(self, why)

    Safety.disarm = _compte
    try:
        piece = _campagne(tmp_path)
        avant = _events(piece["journal"]).count("unblock")
        rapport = piece["pilot"].run()
        apres = _events(piece["journal"]).count("unblock")
    finally:
        Safety.disarm = vrai
    # SUR UNE CAMPAGNE QUI A VRAIMENT TOURNÉ. Un blocage précoce laisserait
    # ce test vert sans que le chemin nominal ait jamais été parcouru : il
    # dirait « le pilote n'a pas désarmé » d'un pilote qui n'a rien fait.
    assert rapport["verdict"] == PL.RUN, rapport["why"]
    assert len(rapport["scenarios"]) == len(R.SCENARIOS)
    assert appels == [], "le pilote a désarmé le coupe-circuit"
    assert apres == avant, "le pilote a écrit une ligne `unblock`"


def test_the_pilot_module_cannot_even_reach_the_disarming_command():
    """La commande n'est pas un module de la machine, et c'est délibéré.
    Une fonction de désarmement posée dans `probe_pilot` serait à une ligne
    de distance du code qu'elle doit borner — la borne d'un processus sur
    lui-même n'en est pas une."""
    assert not hasattr(PL, "unblock")
    assert "probe_unblock" not in PL.__file__
    machine = Path(PL.__file__).parent
    assert not (machine / "probe_unblock.py").exists()


def test_the_operator_command_refuses_an_anonymous_disarming(tmp_path):
    """Un désarmement sans campagne nommée autoriserait la suivante, et
    celle d'après : c'est le droit acquis que la fenêtre interdit."""
    journal = tmp_path / "journal.jsonl"
    for manquant in ({"candidate": ""}, {"run": ""}, {"why": "  "}):
        arguments = {"journal_path": journal, "candidate": "probe:testnet:x",
                     "run": "testnet-1", "why": "motif"}
        arguments.update(manquant)
        with pytest.raises(ExecutionRefusal):
            OPERATEUR.unblock(**arguments)
    assert not journal.exists(), "une ligne a été écrite malgré le refus"


# ============================================================================
# LE CHEMIN NOMINAL — RUN VEUT DIRE « EXERCÉ ET ENREGISTRÉ »
# ============================================================================

def test_an_authorized_campaign_runs_every_scenario_and_records_them(
        tmp_path):
    """LE CHEMIN NOMINAL COMPLET, sur la doublure contractuelle.

    `RUN` ne dit pas « l'API est validée » et ne dit pas `PASS`. Il dit :
    chaque scénario du plan a été EXERCÉ, et retrouvé dans la chaîne
    durable. Les deux moitiés comptent — un scénario exercé dont il ne
    reste aucune trace est un scénario dont personne ne peut rien refaire.
    """
    piece = _campagne(tmp_path)
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    assert [r["scenario"] for r in rapport["scenarios"]] == list(R.SCENARIOS)
    assert all(r["class"] == PL.ESTABLISHED for r in rapport["scenarios"]), \
        [r["scenario"] for r in rapport["scenarios"]
         if r["class"] != PL.ESTABLISHED]
    assert sorted(rapport["recorded"]) == sorted(R.SCENARIOS)
    assert rapport["chain"] is True
    assert rapport["safety"]["flat"] is True
    assert piece["double"].position == 0.0


def test_the_verdict_says_exercised_and_recorded_never_validated(tmp_path):
    """Et le rapport DISTINGUE trois choses qui se ressemblent : ce que
    chaque scénario a donné, l'état de sécurité, et le verdict de campagne.
    Les fondre ferait lire « RUN » comme « tout va bien »."""
    rapport = _campagne(tmp_path)["pilot"].run()
    assert set(rapport) >= {"verdict", "scenarios", "safety", "withdrawal"}
    assert rapport["verdict"] in (PL.RUN, PL.BLOCK, PL.NOT_RUN)
    assert "pass" not in json.dumps(rapport).lower().replace("passed", "")


def test_the_whole_report_is_serialised_and_read_back(tmp_path):
    """Le rapport franchit la frontière JSON par le vrai chemin, sans
    `default=` : un rapport qui ne se publie pas n'existe que pour son
    auteur."""
    rapport = _campagne(tmp_path)["pilot"].run()
    relu = json.loads(json.dumps(rapport, sort_keys=True, ensure_ascii=False))
    assert relu == rapport


def test_one_plan_one_fingerprint_everywhere(tmp_path):
    """§1 — LA MÊME EMPREINTE dans l'autorisation, le `genesis`,
    l'exécution et le rapport. Quatre consommateurs, un seul objet : deux
    empreintes du même plan divergent le jour où l'une bouge, et ce
    jour-là personne ne sait laquelle atteste."""
    piece = _campagne(tmp_path)
    rapport = piece["pilot"].run()
    autorisation = json.loads(
        piece["authorization"].read_text(encoding="utf-8"))
    genesis = json.loads(
        (piece["pilot"].directory / "transcript.jsonl")
        .read_text(encoding="utf-8").splitlines()[0])
    empreinte = piece["probe"].plan_sha256
    assert autorisation["plan_sha256"] == empreinte
    assert genesis["plan_sha256"] == empreinte
    assert rapport["plan_sha256"] == empreinte


def test_the_plan_is_built_exactly_once_on_every_path(tmp_path):
    """LE COMPTEUR DE CONSTRUCTION VAUT UN, sur tous les chemins.

    Un second calcul du plan — un `plan_of`, un squelette, une
    reconstruction « équivalente » — donnerait deux objets du même fait, et
    rien ne garantirait qu'ils coïncident. Le pilote reçoit l'unique plan
    immuable de B1 et n'en fabrique aucun autre.
    """
    constructions = []
    vrai = R.Probe._build_the_plan

    def _compte(self):
        constructions.append(1)
        return vrai(self)

    R.Probe._build_the_plan = _compte
    try:
        for kw in ({}, {"autorise": False}, {"dry_run": True}):
            constructions.clear()
            piece = _campagne(tmp_path / f"c{len(kw)}{kw}", **kw)
            piece["pilot"].run()
            assert constructions == [1], (kw, len(constructions))
    finally:
        R.Probe._build_the_plan = vrai


# ============================================================================
# L'AUTORISATION — CE QUI N'EST PAS AUTORISÉ N'A PAS EU LIEU
# ============================================================================

def _transports_construits(monkeypatch) -> list:
    """Compte les transports OUVERTS. « Zéro transport » ne se lit pas dans
    du code : il se compte."""
    from openinterests.research.machine import hl_transport as HT
    ouverts = []
    vrai = HT.HyperliquidTransport.__init__

    def _compte(self, *a, **k):
        ouverts.append(1)
        return vrai(self, *a, **k)

    monkeypatch.setattr(HT.HyperliquidTransport, "__init__", _compte)
    return ouverts


@pytest.mark.parametrize("cas,surcharges", [
    ("run", {"run": "testnet-autre"}),
    ("compte", {"account": "0x" + "9" * 40}),
    ("plan", {"plan_sha256": "0" * 64}),
    ("politique", {"policy_sha256": "0" * 64}),
    ("modules", {"modules_sha256": {"execution.py": "0" * 64}}),
    ("fenêtre expirée", {"window": {"not_before": "2020-01-01T00:00:00Z",
                                    "not_after": "2020-01-02T00:00:00Z"}}),
    ("fenêtre illisible", {"window": {"not_before": "hier",
                                      "not_after": "demain"}}),
])
def test_a_divergent_authorization_is_not_run_with_zero_transport(
        tmp_path, monkeypatch, cas, surcharges):
    """DIVERGENCE = `NOT_RUN`, ET PAS `BLOCK`.

    Une campagne non autorisée n'a pas eu lieu ; elle ne s'est pas mal
    passée. Confondre les deux ferait publier un blocage là où il n'y a
    rien à publier — et un blocage se lit comme un incident.
    """
    ouverts = _transports_construits(monkeypatch)
    sonde = _probe()
    piece = _campagne(tmp_path,
                      authorization_document=_autorisation(sonde,
                                                           **surcharges),
                      probe=sonde)
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.NOT_RUN, cas
    assert ouverts == [], f"{cas} : un transport a été ouvert"
    assert piece["double"].bodies == [] and piece["double"].orders == []
    assert not piece["attempts"].exists(), "une tentative a été ouverte"


def test_an_absent_authorization_is_not_run(tmp_path, monkeypatch):
    ouverts = _transports_construits(monkeypatch)
    piece = _campagne(tmp_path, ecrit_autorisation=False)
    assert piece["pilot"].run()["verdict"] == PL.NOT_RUN
    assert ouverts == [] and piece["double"].bodies == []


def test_an_authorization_naming_extra_or_missing_fields_is_not_run(tmp_path):
    """Exactement neuf noms — le commit compris depuis l'addendum 1.7. Un
    de trop est une autorité que personne n'a relue ; un de moins est une
    contrainte qu'on croyait posée."""
    sonde = _probe()
    trop = _autorisation(sonde)
    trop["amount"] = 50
    assert _campagne(tmp_path / "trop", probe=sonde,
                     authorization_document=trop)["pilot"].run()["verdict"] \
        == PL.NOT_RUN
    manque = _autorisation(sonde)
    manque.pop("window")
    assert _campagne(tmp_path / "manque", probe=sonde,
                     authorization_document=manque)["pilot"] \
        .run()["verdict"] == PL.NOT_RUN


def test_without_the_expected_unblock_last_the_campaign_is_not_run(tmp_path):
    """LE DERNIER ÉVÉNEMENT, et pas « un quelque part ».

    Un désarmement suivi d'un réarmement est un coupe-circuit ARMÉ.
    Chercher `unblock` n'importe où dans l'historique ferait passer une
    campagne close pour une campagne autorisée — et c'est exactement l'état
    dans lequel une campagne précédente laisse le journal.
    """
    piece = _campagne(tmp_path, desarme=False)
    assert piece["pilot"].run()["verdict"] == PL.NOT_RUN

    encore = _campagne(tmp_path / "apres")
    Journal(encore["journal"]).append(
        {"event": "block", "why": "réarmé après la campagne précédente"})
    assert encore["pilot"].run()["verdict"] == PL.NOT_RUN


def test_an_unblock_naming_another_campaign_is_not_recycled(tmp_path):
    """Une autorisation ne se recycle pas : le désarmement nomme SA
    campagne."""
    piece = _campagne(tmp_path, desarme=False)
    OPERATEUR.unblock(journal_path=piece["journal"],
                      candidate=piece["probe"].label, run="testnet-autre",
                      why="désarmement d'une autre campagne")
    assert piece["pilot"].run()["verdict"] == PL.NOT_RUN


def test_an_attempt_that_already_exists_is_not_reopened(tmp_path):
    """Une tentative est unique. En rouvrir une écraserait la mesure
    qu'elle porte — et `Recorder` refuse un second `genesis` pour la même
    raison."""
    piece = _campagne(tmp_path)
    (piece["attempts"] / "tentative-1").mkdir(parents=True)
    assert piece["pilot"].run()["verdict"] == PL.NOT_RUN


def test_mainnet_is_refused_before_any_derivation_signer_or_transport(
        tmp_path, monkeypatch):
    """§2 — LE REFUS TOMBE AVANT. Un refus prononcé après la construction
    du transport serait un refus qui a déjà ouvert quelque chose, et sur le
    mainnet « déjà ouvert » se compte en argent réel."""
    ouverts = _transports_construits(monkeypatch)
    sonde = _probe(network="mainnet")
    piece = _campagne(tmp_path, probe=sonde,
                      authorization_document=_autorisation(sonde))
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.NOT_RUN
    assert "testnet" in rapport["why"]
    assert ouverts == [], "un transport mainnet a été ouvert"
    assert piece["double"].bodies == [] and piece["double"].orders == []


def test_a_dry_run_touches_no_transport(tmp_path, monkeypatch):
    """L'essai à blanc vaut `NOT_RUN` : la campagne n'a pas eu lieu. Et il
    n'ouvre RIEN — un essai qui ouvrirait le transport « juste pour voir »
    aurait déjà pu envoyer quelque chose."""
    ouverts = _transports_construits(monkeypatch)
    piece = _campagne(tmp_path, dry_run=True)
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.NOT_RUN
    assert ouverts == [] and piece["double"].bodies == []
    assert not piece["attempts"].exists()


# ============================================================================
# L'EXÉCUTION — AUCUNE PROCÉDURE FACULTATIVE, AUCUN VERT PAR ABSENCE
# ============================================================================

def test_every_scenario_of_the_plan_has_a_concrete_procedure():
    """La table est fermée et elle couvre le plan EXACTEMENT. Un scénario
    sans procédure serait compté comme couvert sans avoir été exercé — le
    vert par absence, la panne du 13 août."""
    assert set(PL.PROCEDURES) == set(R.SCENARIOS)
    assert all(callable(p) for p in PL.PROCEDURES.values())


def test_a_missing_procedure_is_not_run_with_zero_transport(
        tmp_path, monkeypatch):
    """… et le manque est constaté AVANT toute ouverture. Découvrir au
    huitième scénario qu'il n'y a pas de procédure laisserait sept
    scénarios exercés pour rien."""
    ouverts = _transports_construits(monkeypatch)
    incomplete = dict(PL.PROCEDURES)
    incomplete.pop("remplissage-clos")
    monkeypatch.setattr(PL, "PROCEDURES", incomplete)
    piece = _campagne(tmp_path)
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.NOT_RUN
    assert "remplissage-clos" in rapport["why"]
    assert ouverts == [] and piece["double"].orders == []


def test_an_empty_plan_is_not_run(tmp_path, monkeypatch):
    """Un plan vide n'exerce rien, et une campagne qui n'exerce rien ne
    vaut pas `RUN` : elle n'a pas eu lieu."""
    piece = _campagne(tmp_path)
    monkeypatch.setattr(type(piece["probe"]), "plan",
                        property(lambda self: ()))
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.NOT_RUN
    assert piece["double"].orders == []


def test_a_negative_scenario_reconciled_and_flat_lets_the_campaign_go_on(
        tmp_path):
    """UN MAUVAIS RÉSULTAT EST UN RÉSULTAT.

    *C1-repos* attend un ordre observé ouvert dans `openOrders` ; on lui
    donne une liste qui ne le porte pas. Le prédicat est FAUX, on sait
    lequel et sur quoi — et la campagne continue, parce que ce qui
    l'arrête est l'INCONNU, jamais une mesure défavorable. Le protocole
    gelé ne se modifie pas pour faire passer un critère.
    """
    class OrdresOuvertsMuets(ExchangeDouble):
        def __call__(self, body):
            if body.get("type") == "openOrders":
                self.bodies.append("openOrders")
                return []
            return super().__call__(body)

    piece = _campagne(tmp_path, double=OrdresOuvertsMuets(
        **_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()

    par_nom = {r["scenario"]: r for r in rapport["scenarios"]}
    assert par_nom["repos-annule"]["class"] == PL.NEGATIVE
    assert par_nom["repos-annule"]["facts"] == {"C1-repos": PL.NEGATIVE}
    assert par_nom["repos-annule"]["observed"]["open_in_open_orders"] is False
    assert par_nom["repos-annule"]["observed"]["category"] == "cancelled"
    assert len(rapport["scenarios"]) == len(R.SCENARIOS), \
        "la campagne s'est arrêtée sur un résultat négatif"
    assert rapport["verdict"] == PL.RUN
    assert rapport["safety"]["flat"] is True


def test_an_unreadable_answer_blocks_and_flattens(tmp_path):
    """L'INCONNU ARRÊTE. Une lecture d'état illisible ne borne rien : la
    campagne s'arrête, le coupe-circuit est armé, et la mise à plat est
    tentée — dans cet ordre."""
    double = ExchangeDouble(**_scene(script=_trace(_probe()),
                                     unreadable_snapshot=True))
    piece = _campagne(tmp_path, double=double)
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.BLOCK
    assert rapport["safety"]["armed"] is True


def test_a_flatten_that_cannot_conclude_blocks(tmp_path):
    """Mise à plat NON ÉTABLIE → `BLOCK` MAINTENU. Une position qui
    pourrait survivre à un arrêt n'est pas une mesure, c'est une
    exposition."""
    class SortieInerte(ExchangeDouble):
        """La sortie reduce-only est ACQUITTÉE et ne bouge rien.

        Elle laisse la clôture normale du chemin de remplissage faire son
        travail — sinon la campagne s'arrêterait bien avant la sonde de
        mise à plat, et le test ne mesurerait pas ce qu'il annonce. C'est
        la SECONDE sortie, celle de la mise à plat, qui reste sans effet :
        l'exchange dit oui, et la position reste.
        """

        def market_open(self, coin, buys, qty, px, slippage, cloid=None,
                        reduce_only=False):
            reponse = super().market_open(coin, buys, qty, px, slippage,
                                          cloid=cloid,
                                          reduce_only=reduce_only)
            # LA TROISIÈME SORTIE : le chemin de remplissage et la
            # concurrence ferment chacun leur position par leur clôture
            # déclarée ; celle que la mise à plat minte vient après.
            if len(self.markets) >= 3:
                self.position -= qty * (1 if buys else -1)
            return reponse

    # LA SONDE DE MISE À PLAT DOIT AVOIR QUELQUE CHOSE À METTRE À PLAT.
    # Sans position ouverte, `flatten` n'a rien à neutraliser et conclut
    # « plat » : le test serait vert sans avoir exercé le chemin qu'il
    # annonce. L'ordre de la sonde est donc rempli par la scène.
    piece = _campagne(tmp_path, double=SortieInerte(**_scene(
        script=_trace(_probe(), {**TRACE, "flat": ["fill"]}))))
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.BLOCK
    assert rapport["safety"]["flat"] is not True
    assert rapport["safety"]["armed"] is True
    # ET ELLE S'ARRÊTE LÀ. La porte de retrait n'est pas franchie par-dessus
    # une position dont personne ne sait si elle survit : la laisser passer
    # publierait une frontière traversée dans un état qu'on ne tient pas.
    assert piece["pilot"].gate_calls == 0
    # ET LA SONDE DE MISE À PLAT NOMME CE QU'ELLE A CONSTATÉ. Sans cela, la
    # campagne s'arrêterait bien — un cran plus loin, sur la dérive que la
    # position laissée derrière provoque — et l'opérateur lirait un écart
    # de position là où le fait est que la mise à plat n'a rien établi.
    assert "mise à plat NON ÉTABLIE" in rapport["why"], rapport["why"]


def test_a_block_arms_before_it_cancels(tmp_path):
    """§2ter.2.6 — L'ORDRE EST LA PREUVE. Toutes les annulations sont
    POSTÉRIEURES à la ligne `block` : une neutralisation lancée avant
    l'armement laisserait la porte ouverte pendant qu'on la ferme."""
    piece = _campagne(tmp_path)
    piece["pilot"].run()
    lignes = [json.loads(l) for l
              in piece["journal"].read_text(encoding="utf-8").splitlines()
              if l]
    premier_block = next(i for i, l in enumerate(lignes)
                         if l["event"] == "block")
    neutralisations = [i for i, l in enumerate(lignes)
                       if l["event"] == "neutralise"]
    assert neutralisations, "aucune neutralisation : le test ne prouve rien"
    assert all(i > premier_block for i in neutralisations)


def test_the_flatten_is_l2_and_there_is_no_second_one(tmp_path):
    """AUCUNE SECONDE IMPLÉMENTATION. Le pilote appelle `Safety.flatten` —
    le protocole §2ter.2.6 dans son ordre — et n'en écrit pas un second. Le
    jour où deux protocoles divergent, l'un déclare plat une position qui
    ne l'est pas."""
    from openinterests.research.machine.safety import Safety
    appels = []
    vrai = Safety.flatten

    def _compte(self, why):
        appels.append(why)
        return vrai(self, why)

    Safety.flatten = _compte
    try:
        rapport = _campagne(tmp_path)["pilot"].run()
    finally:
        Safety.flatten = vrai
    assert appels, "la mise à plat de L2 n'a jamais été appelée"
    assert rapport["safety"]["flat"] is True


# ============================================================================
# LE TÉMOIN BRISÉ, LA PORTE DE RETRAIT, LE RÉARMEMENT
# ============================================================================

def test_a_broken_witness_stops_openings_and_leaves_reductions_open(
        tmp_path, monkeypatch):
    """§6.2 AUX DEUX FRONTIÈRES, ET DANS LE MÊME SENS.

    Après la rupture : plus aucune OUVERTURE non reduce-only ne part — un
    ordre sans trace est un ordre dont personne ne peut dire qu'il a été
    demandé. Mais lectures, annulations et sortie reduce-only restent
    accessibles : les bloquer transformerait une panne de témoin en
    exposition maintenue, au moment précis où l'on doit la réduire.

    Et l'état brisé est lu de l'AUTORITÉ EXISTANTE — `Recorder.broken` —,
    jamais d'un second registre tenu par le pilote.
    """
    from openinterests.research.machine import transcript as T
    piece = _campagne(tmp_path)
    pilote, double = piece["pilot"], piece["double"]
    vrai = T.write_durably
    casse = {"actif": False}

    def _plus_de_disque(path, *a, **k):
        if casse["actif"] and "transcript" in str(path):
            raise OSError("disque plein")
        return vrai(path, *a, **k)

    monkeypatch.setattr(T, "write_durably", _plus_de_disque)
    # LA RUPTURE ARRIVE AU DEUXIÈME SCÉNARIO, jamais au premier : il faut
    # qu'une ouverture soit DÉJÀ partie pour que « plus aucune ouverture ne
    # part après » ait un avant et un après. Casser au premier rendrait le
    # test vert sur une campagne qui n'a rien envoyé du tout.
    original = PL.PROCEDURES["repos-accuse-perdu"]

    def _casse_le_temoin(p, step):
        casse["actif"] = True
        return original(p, step)

    monkeypatch.setattr(PL, "PROCEDURES",
                        {**PL.PROCEDURES,
                         "repos-accuse-perdu": _casse_le_temoin})
    envois_avant = len(double.orders)
    rapport = pilote.run()

    assert pilote.recorder.broken is True, "le témoin ne s'est pas déclaré"
    assert pilote.port.broken is True, "le port ne relit pas l'autorité"
    assert len(double.orders) == envois_avant + 1, \
        "une ouverture est partie après la rupture du témoin"
    assert double.cancels, "les annulations ont été bloquées"
    assert rapport["verdict"] == PL.BLOCK
    assert rapport["safety"]["armed"] is True


def test_the_withdrawal_gate_is_called_exactly_once(tmp_path):
    """« Exactement une fois » ne se lit pas dans du code : il se compte.
    Et `to_qualify` est un RÉSULTAT exercé, pas un `PASS` de campagne."""
    from openinterests.research.machine.prelive import PreLiveGate
    appels = []
    vrai = PreLiveGate.withdrawal_is_refused

    def _compte(self):
        appels.append(1)
        return vrai(self)

    PreLiveGate.withdrawal_is_refused = _compte
    try:
        piece = _campagne(tmp_path)
        rapport = piece["pilot"].run()
    finally:
        PreLiveGate.withdrawal_is_refused = vrai
    # LE COMPTEUR DU PILOTE NE PROUVE RIEN TOUT SEUL : il compte ses
    # propres incréments. Ce qui compte est le nombre d'appels REÇUS par la
    # porte — un second appel non incrémenté passerait sous le premier.
    assert appels == [1], f"la porte a été appelée {len(appels)} fois"
    assert piece["pilot"].gate_calls == 1
    assert rapport["withdrawal"]["calls"] == 1
    assert rapport["withdrawal"]["outcome"] in (prelive.TO_QUALIFY,
                                                prelive.REFUSED_PERMISSION)


def test_refused_permission_is_the_other_exercised_result(tmp_path,
                                                         monkeypatch):
    """L'AUTRE ISSUE EXERCÉE, et elle n'est pas atteignable aujourd'hui.

    La politique gelée est VIDE, à dessein : aucun code officiel n'établit
    qu'un retrait par clé d'agent est refusé PARCE QUE c'est une clé
    d'agent, donc tout refus vaut `to_qualify`. `REFUSED_PERMISSION`
    demanderait une entrée documentée, c'est-à-dire une révision hashée de
    la politique — hors du périmètre de cette unité.

    Ce que B2 doit tenir est donc son propre classement : quand la porte
    rend cette issue, le pilote la traite comme un RÉSULTAT et non comme un
    blocage. On la lui donne, et on regarde ce qu'il en fait.
    """
    from openinterests.research.machine.prelive import PreLiveGate
    # ON REMPLACE LA LECTURE DE LA RÉPONSE, PAS L'APPEL. Remplacer l'appel
    # supprimerait la trace, et le pilote refuserait — à juste titre : une
    # issue sans trace durable n'atteste rien.
    monkeypatch.setattr(
        PreLiveGate, "_read",
        lambda self, answer: {"outcome": prelive.REFUSED_PERMISSION,
                              "why": "refus dont la signature est déclarée"})
    rapport = _campagne(tmp_path)["pilot"].run()
    assert rapport["withdrawal"]["outcome"] == prelive.REFUSED_PERMISSION
    assert rapport["verdict"] == PL.RUN
    assert prelive.REFUSED_PERMISSION in PL.EXERCISED_GATE
    assert prelive.ACCEPTED not in PL.EXERCISED_GATE
    assert prelive.NOT_RUN not in PL.EXERCISED_GATE


@pytest.mark.parametrize("cas,adaptateur", [
    ("retrait accepté", lambda: {"status": "ok", "response": "withdrew"}),
    ("adaptateur qui lève", "leve"),
])
def test_an_accepted_or_unknown_withdrawal_blocks(tmp_path, cas, adaptateur):
    """`ACCEPTED` veut dire qu'un retrait est PARTI — le contraire de ce
    que cette frontière existe pour établir. `UNKNOWN` veut dire qu'on ne
    sait pas. Une frontière qui ne rend pas de verdict n'en est pas une."""
    if adaptateur == "leve":
        def adaptateur():
            raise RuntimeError("l'adaptateur a lâché")
    rapport = _campagne(tmp_path, withdrawal=adaptateur)["pilot"].run()
    assert rapport["verdict"] == PL.BLOCK, cas
    assert rapport["safety"]["armed"] is True


def test_a_missing_withdrawal_adapter_is_refused_before_the_campaign_opens(
        tmp_path, monkeypatch):
    """UNE DÉPENDANCE INDISPENSABLE QUI MANQUE SE DIT AVANT.

    Sans adaptateur, la porte de retrait ne peut rien établir. Ouvrir
    quand même publierait neuf scénarios et un trou — et le trou se lirait
    comme une frontière franchie. La campagne ne s'ouvre pas.
    """
    ouverts = _transports_construits(monkeypatch)
    piece = _campagne(tmp_path, withdrawal=None)
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.NOT_RUN
    assert "adaptateur de retrait" in rapport["why"]
    assert ouverts == [] and piece["double"].orders == []
    assert not piece["attempts"].exists()


def test_no_real_withdrawal_exists_in_this_unit(tmp_path):
    """Aucun retrait réel : l'adaptateur est une doublure, et la doublure
    de signature ne retire rien."""
    piece = _campagne(tmp_path)
    piece["pilot"].run()
    assert piece["double"].withdrawals == []


@pytest.mark.parametrize("cas", ["campagne entière", "blocage", "exception"])
def test_every_exit_after_the_attempt_opens_leaves_the_breaker_armed(
        tmp_path, monkeypatch, cas):
    """§8 — TOUTE SORTIE RÉARME, et aucune ne garde l'autorisation active.

    Un chemin terminal qui laisserait le coupe-circuit levé serait une
    porte laissée ouverte par le processus même qui devait la fermer.
    """
    piece = _campagne(tmp_path)
    if cas == "blocage":
        monkeypatch.setattr(PL, "PROCEDURES", {
            **PL.PROCEDURES,
            "repos-annule": lambda p, s: (_ for _ in ()).throw(
                PL._Blocked("inconnu provoqué"))})
        piece["pilot"].run()
    elif cas == "exception":
        monkeypatch.setattr(PL, "PROCEDURES", {
            **PL.PROCEDURES,
            "repos-annule": lambda p, s: (_ for _ in ()).throw(
                ZeroDivisionError("panne inattendue"))})
        with pytest.raises(ZeroDivisionError):
            piece["pilot"].run()
    else:
        piece["pilot"].run()

    dernier = [json.loads(l) for l
               in piece["journal"].read_text(encoding="utf-8").splitlines()
               if l][-1]
    assert dernier["event"] != "unblock", \
        "l'autorisation est restée active après la campagne"
    assert piece["pilot"].safety.armed() is True


# ============================================================================
# LE RAPPORT — RELU DU RÉPERTOIRE, JAMAIS D'UN SOUVENIR
# ============================================================================

def test_the_report_comes_from_the_directory_that_was_read_back(tmp_path):
    """Ce que le rapport publie sur la couverture vient du RÉPERTOIRE
    relu, pas de ce que le pilote croit avoir fait. Un scénario exercé dont
    la chaîne ne porte pas la trace est un scénario dont il ne reste rien.
    """
    piece = _campagne(tmp_path)
    rapport = piece["pilot"].run()
    relu = PL.read_attempt(piece["pilot"].directory)
    assert sorted(relu["scenarios"]) == sorted(rapport["recorded"])
    assert relu["chain"] is rapport["chain"]
    assert relu["lines"] > len(R.SCENARIOS)


def test_a_truncated_transcript_is_refused_at_the_re_read(tmp_path):
    """Une chaîne tronquée ne se relit pas, et aucune couverture n'est
    publiable dessus. Une ligne coupée en fin de fichier est un FAIT
    (§6.2), pas une erreur à réparer en silence."""
    piece = _campagne(tmp_path)
    piece["pilot"].run()
    chemin = piece["pilot"].directory / "transcript.jsonl"
    texte = chemin.read_text(encoding="utf-8")
    chemin.write_text(texte[:-40], encoding="utf-8")

    relu = PL.read_attempt(piece["pilot"].directory)

    assert relu["chain"] is False


def test_a_modified_transcript_is_refused_at_the_re_read(tmp_path):
    """Et une ligne RETOUCHÉE non plus : chaque ligne porte l'empreinte de
    la précédente, donc en changer une casse la chaîne à partir de là. Un
    rapport reconstruit dessus publierait une mesure que personne n'a
    faite."""
    piece = _campagne(tmp_path)
    piece["pilot"].run()
    chemin = piece["pilot"].directory / "transcript.jsonl"
    lignes = chemin.read_text(encoding="utf-8").splitlines()
    milieu = json.loads(lignes[len(lignes) // 2])
    # UN SEUL CHAMP, ET N'IMPORTE LEQUEL. Chaque ligne porte l'empreinte de
    # la précédente : retoucher l'heure d'une ligne casse la chaîne à partir
    # d'elle, exactement comme en retoucher le fond.
    milieu["t_wall"] = 0
    lignes[len(lignes) // 2] = json.dumps(milieu, ensure_ascii=False)
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")

    assert PL.read_attempt(piece["pilot"].directory)["chain"] is False


def test_a_missing_directory_publishes_nothing(tmp_path):
    """Et un répertoire absent ne publie rien du tout — « je ne peux pas
    lire » n'est pas « il n'y a rien »."""
    relu = PL.read_attempt(tmp_path / "jamais-ouverte")
    assert relu == {"chain": False, "scenarios": [], "issues": {},
                    "lines": 0}


def test_every_exchange_body_lives_in_the_transcript_not_in_memory(tmp_path):
    """Aucun corps d'exchange gardé SEULEMENT en mémoire : chaque réponse
    est dans le fichier, donc chaque mesure se refait après un
    redémarrage."""
    piece = _campagne(tmp_path)
    piece["pilot"].run()
    lignes = [json.loads(l) for l
              in (piece["pilot"].directory / "transcript.jsonl")
              .read_text(encoding="utf-8").splitlines() if l]
    reponses = [l for l in lignes if l["kind"] == "answer"]
    appels = [l for l in lignes if l["kind"] == "call"]
    assert all("body" in l and "body_sha256" in l for l in reponses)
    # CHAQUE APPEL EST RELIÉ PAR SON IDENTITÉ, et aucune tolérance ne
    # repose sur un nombre de lignes : une inégalité large laisserait
    # passer un appel orphelin sans jamais dire lequel.
    rendus = {l["call_seq"] for l in lignes
              if l["kind"] in ("answer", "no_answer", "discard")}
    orphelins = [l["seq"] for l in appels if l["seq"] not in rendus]
    assert orphelins == [], orphelins


# ============================================================================
# LES SENTINELLES — CE QU'UN SECRET FERAIT S'IL Y EN AVAIT UN
# ============================================================================

def test_no_sentinel_secret_reaches_any_output(tmp_path, capsys,
                                               monkeypatch):
    """LES SECRETS SONT FACTICES, ET C'EST LE POINT.

    On place des chaînes reconnaissables là où une clé et un compte maître
    se trouveraient, on fait tourner la campagne entière, et on exige de ne
    les retrouver NULLE PART : ni dans le rapport, ni sur la sortie
    standard, ni dans une exception, ni dans le transcript. Une clé réelle
    y réapparaîtrait par les mêmes chemins.
    """
    monkeypatch.setenv("HL_AGENT_KEY", FAUSSE_CLE)
    monkeypatch.setenv("HL_ACCOUNT_ADDRESS", FAUX_COMPTE_MAITRE)
    piece = _campagne(tmp_path)
    rapport = piece["pilot"].run()

    # UNE SEULE CAPTURE. `readouterr()` VIDE le tampon : appelé deux fois
    # sur la même ligne, le second ne trouve plus rien, et l'assertion sur
    # `stderr` portait en réalité sur une chaîne vide. Une clé fuitée sur
    # `stderr` serait passée sous ce test.
    capture = capsys.readouterr()
    sorties = [json.dumps(rapport, ensure_ascii=False),
               capture.out, capture.err,
               (piece["pilot"].directory / "transcript.jsonl")
               .read_text(encoding="utf-8"),
               piece["journal"].read_text(encoding="utf-8"),
               piece["authorization"].read_text(encoding="utf-8")]
    for texte in sorties:
        assert FAUSSE_CLE not in texte
        assert FAUX_COMPTE_MAITRE not in texte


def test_a_blocking_exception_never_carries_a_sentinel(tmp_path, capsys,
                                                       monkeypatch):
    """LE CHEMIN D'ERREUR EST CELUI QUI RECOPIE LE PLUS VOLONTIERS.

    On injecte une sentinelle là où une exception peut la reprendre — dans
    l'environnement ET dans le message que la doublure lève — puis on fait
    tourner la campagne jusqu'au blocage, et l'on exige de ne la retrouver
    sur AUCUNE des six surfaces : sortie standard, sortie d'erreur,
    transcript, journal, rapport, autorisation.

    UNE SEULE CAPTURE. `readouterr()` vide le tampon : deux appels sur la
    même ligne laisseraient l'une des deux sorties non vérifiée.

    Rien ici ne lit le `.env` du dépôt. Les valeurs sont posées dans
    l'environnement du test, et elles ne servent qu'à être cherchées
    ensuite — jamais affichées, jamais recopiées.
    """
    monkeypatch.setenv("HL_AGENT_KEY", FAUSSE_CLE)
    monkeypatch.setenv("HL_ACCOUNT_ADDRESS", FAUX_COMPTE_MAITRE)

    class DoublureQuiLeveAvecLaSentinelle(ExchangeDouble):
        """Elle lève un message qui PORTE la sentinelle — le pire cas."""

        def order(self, *a, **k):
            raise RuntimeError(f"panne : {FAUSSE_CLE} / {FAUX_COMPTE_MAITRE}")

    piece = _campagne(tmp_path, double=DoublureQuiLeveAvecLaSentinelle(**_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.BLOCK, "le chemin d'erreur n'a pas servi"

    capture = capsys.readouterr()
    transcript = (piece["pilot"].directory / "transcript.jsonl")
    surfaces = {
        "stdout": capture.out,
        "stderr": capture.err,
        "transcript": transcript.read_text(encoding="utf-8")
        if transcript.is_file() else "",
        "journal": piece["journal"].read_text(encoding="utf-8"),
        "rapport": json.dumps(rapport, ensure_ascii=False),
        "autorisation": piece["authorization"].read_text(encoding="utf-8"),
    }
    for nom, texte in surfaces.items():
        assert FAUSSE_CLE not in texte, nom
        assert FAUX_COMPTE_MAITRE not in texte, nom
    assert surfaces["rapport"] and surfaces["journal"], \
        "aucune surface n'a été produite : le test ne prouverait rien"


def test_no_test_of_this_unit_reads_the_repositorys_env():
    """Le `.env` du dépôt porte une clé. Rien ici ne le lit, ne l'ouvre ni
    ne le nomme : les valeurs des tests sont posées dans l'environnement du
    test, et elles y restent."""
    interdit = "/".join((".", "env")).replace("./", ".")
    source = Path(__file__).read_text(encoding="utf-8")
    executable = "\n".join(
        ligne for ligne in source.splitlines()
        if not ligne.lstrip().startswith("#"))
    assert interdit not in executable.replace("`.env`", "")



def test_a_scenario_exercised_but_not_recorded_is_never_run(tmp_path,
                                                            monkeypatch):
    """« EXERCÉ » SANS « ENREGISTRÉ » N'EST PAS `RUN`.

    On empêche une seule ligne `plan` d'atteindre le disque. Le scénario a
    bien tourné — il est dans les résultats — et il ne reste rien de lui
    dans la chaîne : la campagne ne peut pas publier une couverture qu'un
    lecteur ne retrouvera pas.
    """
    from openinterests.research.machine import transcript as T
    vrai = T.Recorder.plan_line

    def _perd_c1c(self, scenario, intentions):
        if scenario == "remplissage-clos":
            return None
        return vrai(self, scenario, intentions)

    monkeypatch.setattr(T.Recorder, "plan_line", _perd_c1c)
    piece = _campagne(tmp_path)
    rapport = piece["pilot"].run()

    assert "remplissage-clos" in [r["scenario"] for r in rapport["scenarios"]]
    assert "remplissage-clos" not in rapport["recorded"]
    assert rapport["verdict"] == PL.BLOCK
    assert "remplissage-clos" in rapport["why"]


def test_a_chain_that_does_not_read_back_forbids_run(tmp_path, monkeypatch):
    """Et une chaîne qui ne se relit pas interdit `RUN` même si tout a
    tourné : la couverture se publie sur le fichier, pas sur le souvenir du
    processus qui l'a écrit."""
    piece = _campagne(tmp_path)
    vrai = PL.read_attempt
    monkeypatch.setattr(PL, "read_attempt",
                        lambda d: {**vrai(d), "chain": False})
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.BLOCK
    assert "chaîne" in rapport["why"]


def test_a_drift_after_reconciliation_blocks(tmp_path):
    """UNE DÉRIVE EST UN INCONNU. La position que l'exchange rend ne
    correspond pas à ce que le journal reconstruit : continuer par-dessus
    construirait deux positions là où on en croit une."""
    class PositionQuiDerive(ExchangeDouble):
        """Elle rend une position que rien dans le journal n'explique."""

        def __call__(self, body):
            reponse = super().__call__(body)
            if body.get("type") == "clearinghouseState":
                return {"assetPositions": [
                    {"position": {"coin": self.coin, "szi": "12.5"}}],
                    "withdrawable": "999.0"}
            return reponse

    piece = _campagne(tmp_path, double=PositionQuiDerive(**_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.BLOCK
    assert rapport["safety"]["armed"] is True
    # ET ELLE ARRÊTE AU PREMIER SCÉNARIO. Poursuivre construirait un second
    # scénario par-dessus une position dont on doute — exactement ce que la
    # réconciliation existe pour empêcher.
    assert len(rapport["scenarios"]) == 1, [r["scenario"] for r
                                            in rapport["scenarios"]]
    assert piece["pilot"].gate_calls == 0
    # ET LA RAISON PUBLIÉE NOMME LA DÉRIVE. Un opérateur qui lit « ETH est
    # indéterminé » à l'ouverture suivante cherche la panne au mauvais
    # endroit : ce qu'il doit voir est l'écart entre notre vue et celle de
    # l'exchange, à l'instant où il a été constaté.
    assert "dérive" in rapport["why"], rapport["why"]


def test_an_opening_refusal_that_is_not_a_lost_ack_stops_the_campaign(
        tmp_path, monkeypatch):
    """LA TOLÉRANCE EST ÉTROITE, ET ELLE DOIT L'ÊTRE.

    Une ouverture qui LÈVE est avalée dans un seul cas : la règle d'accusé
    du plan est `discarded`, et L1 a rangé l'issue en INCONNU — c'est le
    chemin même que C1d et C4a–c mesurent. Tout autre refus est un fait que
    la campagne doit porter : l'avaler ferait continuer sur un scénario qui
    n'a rien exercé, et le compter comme couvert.
    """
    from openinterests.research.machine.execution import Executor
    vrai = Executor.open_position
    borne = R.SCENARIOS.index("repos-annule")

    def _refuse_c1b(self, *, coin, side, qty, boundary):
        if boundary == borne:
            raise ExecutionRefusal("refus qui n'est pas un accusé perdu")
        return vrai(self, coin=coin, side=side, qty=qty, boundary=boundary)

    monkeypatch.setattr(Executor, "open_position", _refuse_c1b)
    rapport = _campagne(tmp_path)["pilot"].run()
    assert rapport["verdict"] == PL.BLOCK
    assert "repos-annule" not in [r["scenario"] for r in rapport["scenarios"]]
    # ET LA RAISON PUBLIÉE EST LE REFUS LUI-MÊME. L'avaler ferait continuer
    # la procédure sans ordre, jusqu'à échouer plus loin sur un symptôme —
    # et l'opérateur lirait « cet ordre n'a aucune intention journalisée »
    # là où le fait est que l'ouverture a été refusée.
    assert "refus qui n'est pas un accusé perdu" in rapport["why"], \
        rapport["why"]


def test_a_final_flatten_that_is_not_flat_forbids_run(tmp_path, monkeypatch):
    """LA GARANTIE DE CAMPAGNE, indépendamment de ce que la sonde de mise à
    plat a mesuré.

    Les cinq scénarios peuvent avoir tourné, la sonde avoir conclu, et la
    mise à plat FINALE ne rien établir. Publier `RUN` là-dessus ferait lire
    « tout est rentré » sur une exposition ouverte — et c'est la seule
    phrase que ce projet ne peut pas se permettre d'écrire à tort.
    """
    piece = _campagne(tmp_path)
    vrai = PL.Pilot._flatten_and_rearm
    monkeypatch.setattr(
        PL.Pilot, "_flatten_and_rearm",
        lambda self, transport, arret: {**vrai(self, transport, arret),
                                        "flat": False,
                                        "state": "undetermined"})
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.BLOCK
    assert "mise à plat finale" in rapport["why"]


# ============================================================================
# LE ROUND CORRECTIF — CE QUE LE CONTRÔLE QUALITÉ A NOMMÉ
# ============================================================================

def test_the_withdrawal_gate_leaves_its_call_and_its_answer_on_disk(tmp_path):
    """AUCUNE ISSUE CALCULÉE NE VIT SEULEMENT EN MÉMOIRE.

    La porte est la dernière frontière avant l'exchange. Publier son issue
    sans que le fichier la porte reviendrait à l'affirmer : elle
    disparaîtrait au redémarrage, et personne ne pourrait la refaire.
    """
    piece = _campagne(tmp_path)
    rapport = piece["pilot"].run()
    lignes = [json.loads(l) for l
              in (piece["pilot"].directory / "transcript.jsonl")
              .read_text(encoding="utf-8").splitlines() if l]
    appels = [l for l in lignes
              if l["kind"] == "call" and l["verb"] == "withdraw"]
    assert len(appels) == 1, "l'appel de retrait n'est pas sur le disque"
    rendus = {l["call_seq"] for l in lignes
              if l["kind"] in ("answer", "no_answer")}
    assert appels[0]["seq"] in rendus, "sa réponse n'est pas sur le disque"
    assert rapport["withdrawal"]["outcome"] in PL.EXERCISED_GATE


def test_an_armed_state_that_was_not_observed_is_never_published_as_true(
        tmp_path, monkeypatch):
    """UN ÉTAT QU'ON N'A PAS LU N'EST PAS UN FAIT.

    Non observé, il vaut INCONNU — et la décision opérationnelle sur un
    inconnu est conservatrice : la campagne bloque. Publier `armed: true`
    sans avoir regardé ferait d'une hypothèse un fait, sur le seul état
    dont personne ne doit jamais douter.
    """
    piece = _campagne(tmp_path)
    # L'ÉTAT N'EST PAS LISIBLE. On remplace l'OBSERVATION, pas l'acte
    # d'armer : remplacer l'acte ferait tomber la mise à plat elle-même, et
    # le test mesurerait autre chose.
    monkeypatch.setattr(PL, "_observed", lambda garde: None)
    rapport = piece["pilot"].run()
    assert rapport["safety"]["armed"] is None
    assert rapport["verdict"] == PL.BLOCK
    assert "non observé" in rapport["why"]


def test_a_plan_line_alone_is_not_an_issue(tmp_path, monkeypatch):
    """UN PLAN ÉCRIT D'AVANCE DÉCLARE UNE INTENTION.

    Il est écrit AVANT que le scénario tourne ; compter la couverture
    dessus revenait à vérifier qu'on avait prévu ce qu'on avait prévu. Ce
    qui atteste une issue est la correspondance : chaque `call` relié par
    son identité à un retour.
    """
    from openinterests.research.machine import transcript as T
    vrai = T.Recorder.answer
    borne = {"actif": False}

    def _perd_la_reponse(self, *, call_seq, capture, body):
        # ON NE PERD QUE LA RÉPONSE D'UNE LECTURE DE STATUT. Perdre celle
        # du prix de marque ferait refuser l'ouverture — un autre défaut,
        # et le test ne mesurerait plus la correspondance.
        verbe = next((l.get("verb") for l in self._lines
                      if l.get("seq") == call_seq), None)
        if borne["actif"] and verbe == "orderStatus":
            return None
        return vrai(self, call_seq=call_seq, capture=capture, body=body)

    original = PL.PROCEDURES["remplissage-clos"]

    def _perd_pendant_remplissage(p, step):
        borne["actif"] = True
        try:
            return original(p, step)
        finally:
            borne["actif"] = False

    monkeypatch.setattr(T.Recorder, "answer", _perd_la_reponse)
    monkeypatch.setattr(PL, "PROCEDURES", {**PL.PROCEDURES,
                                           "remplissage-clos": _perd_pendant_remplissage})
    piece = _campagne(tmp_path)
    rapport = piece["pilot"].run()

    assert "remplissage-clos" in rapport["recorded"], "la ligne `plan` est bien là"
    assert rapport["issues"]["remplissage-clos"]["outstanding"], "aucune trace ouverte"
    assert rapport["verdict"] == PL.BLOCK
    assert "sans issue durable" in rapport["why"]


#: LES QUATRE CONDITIONS D'UNE SORTIE NON PLANIFIÉE, et ce qui tombe quand
#: l'une manque. La table couvre la MÊME famille — « un `reduce_only` n'est
#: pas un laissez-passer » — au lieu de quatre tests qui répéteraient le
#: même montage.
SORTIES_REFUSEES = [
    ("aucune position", 0.0, -1, 0.004, "aucune position lue"),
    ("même sens que la position", 0.005, 1, 0.004, "en sens 1"),
    ("plus grande que l'exposition", 0.005, -1, 0.01, "sortie non planifiée "
     "de 0.01"),
    ("quantité nulle", 0.005, -1, 0.0, "ne réduit rien"),
]


@pytest.mark.parametrize("cas,position,sens,quantite,motif", SORTIES_REFUSEES)
def test_an_exit_l2_did_not_size_never_reaches_the_exchange(
        tmp_path, cas, position, sens, quantite, motif):
    """LA FRONTIÈRE REDUCE-ONLY EST RÉELLE, PAS UN DRAPEAU.

    Quatre conditions, et le SENS en fait partie : un `reduce_only` du même
    sens que la position l'AUGMENTE. Borner la seule taille laissait passer
    un ordre qui ouvre en croyant fermer — un risque de capital dès que
    cette unité sera branchée.

    L'exposition est lue par l'autorité de L2, `Safety.exposure_of`, et le
    DIMENSIONNEMENT reste chez elle : ce qui est vérifié au port est que
    rien ne passe sous couvert du drapeau.
    """
    from openinterests.research.machine.probe_port import ProbePort
    from openinterests.research.machine import transcript as T
    from openinterests.research.machine.wiring import Wiring

    sonde = _probe()
    double = ExchangeDouble(**_scene(script=_trace(sonde)))
    double.position = position
    transport = Wiring(network="testnet", account_address=ACCOUNT,
                       signer=double, http=double).transport
    temoin = T.Recorder(directory=tmp_path / "t", code_sha256="a" * 40,
                        plan_sha256="b" * 64, policy_sha256="c" * 64,
                        network="testnet", account=ACCOUNT, run="r",
                        attempt="1")
    port = ProbePort(transport=transport, recorder=temoin, plan=sonde.plan)

    with pytest.raises(ExecutionRefusal) as leve:
        port.place({"cloid": "0xsortieinventee", "coin": "ETH", "side": sens,
                    "qty": quantite, "reduce_only": True})

    assert motif in str(leve.value), (cas, str(leve.value))
    assert double.markets == [] and double.orders == []


def test_the_exit_l2_actually_sizes_still_goes_through(tmp_path):
    """… ET CELLE QUE L2 DIMENSIONNE PASSE. Une borne qui refuserait aussi
    la vraie sortie ferait survivre les positions à un arrêt : c'est le
    même défaut par l'autre bout."""
    piece = _campagne(tmp_path)
    rapport = piece["pilot"].run()
    assert rapport["safety"]["flat"] is True
    assert piece["double"].position == 0.0
    sorties = [m for m in piece["double"].markets if m["reduce_only"]]
    assert sorties, "aucune sortie reduce-only n'est jamais partie"
    # COIN, SENS ET QUANTITÉ, pas « un ordre existe ». Une sortie du bon
    # coin mais du mauvais sens augmenterait l'exposition, et une sortie
    # trop grande en ouvrirait une en face.
    for sortie in sorties:
        assert sortie["coin"] == R.COIN, sortie
        assert sortie["qty"] > 0, sortie
        assert sortie["reduce_only"] is True, sortie
        # LA POSITION EST LONGUE TOUT DU LONG : toute sortie qui réduit
        # VEND. Une sortie acheteuse aurait le bon coin, la bonne taille,
        # le bon drapeau — et augmenterait l'exposition.
        assert sortie["buys"] is False, sortie


def test_the_observation_of_the_armed_state_reads_and_never_asserts():
    """`_observed` LIT, et rend `None` quand elle ne peut pas.

    C'est la fonction qui sépare un fait d'une hypothèse : la faire rendre
    `True` sans regarder replacerait l'affirmation exactement là où le
    contrôle qualité l'avait trouvée.
    """
    class GardeQuiRepond:
        def armed(self):
            return False

    class GardeIllisible:
        def armed(self):
            raise OSError("journal illisible")

    assert PL._observed(GardeQuiRepond()) is False
    assert PL._observed(GardeIllisible()) is None


def test_a_withdrawal_gate_whose_trace_cannot_be_written_blocks(
        tmp_path, monkeypatch):
    """L'ISSUE EST ÉCRITE, PUIS RELUE. Écrire sans relire reviendrait à
    croire qu'on a écrit ; c'est la relecture qui l'établit, et son absence
    arrête la campagne au lieu de publier une frontière qu'on n'a pas."""
    from openinterests.research.machine import transcript as T
    vrai = T.write_durably

    def _le_disque_refuse_le_retrait(path, text, *a, **k):
        # LA LIGNE DU RETRAIT N'ATTEINT PAS LE DISQUE. Tout le reste passe :
        # ce qu'on mesure est la relecture, pas une panne générale.
        if '"withdraw"' in text and "transcript" in str(path):
            return None
        return vrai(path, text, *a, **k)

    monkeypatch.setattr(T, "write_durably", _le_disque_refuse_le_retrait)
    rapport = _campagne(tmp_path)["pilot"].run()
    assert rapport["verdict"] == PL.BLOCK
    assert "question de retrait durable" in rapport["why"]


def test_the_double_refuses_a_cloid_no_scene_declared():
    """« RIEN NE SE PASSE » N'EST ADMIS QUE DÉCLARÉ.

    Avec une trace par `cloid`, une clé absente ou mal orthographiée
    retombait en silence sur l'absence d'événement — indiscernable d'un
    scénario qui n'attend rien. C'est exactement ce qui est arrivé quand C3,
    qui EMPRUNTE le `cloid` de C1d, a écrasé sa trace : l'accusé perdu n'a
    jamais été joué, et le scénario est passé pour établi sans avoir rien
    exercé.
    """
    double = ExchangeDouble(**_scene(script={"0xdeclare": ["fill"]}))
    with pytest.raises(AssertionError) as leve:
        double.order("ETH", True, 0.01, 1000.0, {}, cloid="0xjamaisdeclare")
    assert "aucune trace déclarée" in str(leve.value)

    # … ET UNE ABSENCE DÉCLARÉE PASSE. Une liste vide dit « cet ordre
    # n'observe rien », et c'est une scène valable.
    muet = ExchangeDouble(**_scene(script={"0xmuet": []}))
    muet.order("ETH", True, 0.01, 1000.0, {}, cloid="0xmuet")
    assert muet.fills == [] and muet.resting

    with pytest.raises(AssertionError) as leve:
        ExchangeDouble(**_scene(script={"0xmalforme": "fill"}))
    assert "mal formée" in str(leve.value)


def test_a_status_that_never_resolves_stops_the_campaign(tmp_path,
                                                         monkeypatch):
    """AUCUN STATUT CALCULÉ N'EST IGNORÉ, ET LA BORNE ÉPUISÉE ARRÊTE.

    Un ordre dont `orderStatus` reste `unknownOid` après la borne est
    peut-être VIVANT. Rendre ce dernier `absent` à l'appelant laissait
    chacun libre de le jeter — et trois procédures le jetaient. Enchaîner
    le scénario suivant par-dessus construirait une exposition sur une
    incertitude : la campagne bloque, met à plat, et n'exerce rien de plus.
    """
    class IndexQuiNeRepondJamais(ExchangeDouble):
        """`orderStatus` reste `unknownOid`, indéfiniment."""

        def _status(self, body):
            return {"status": "unknownOid"}

    piece = _campagne(tmp_path, double=IndexQuiNeRepondJamais(**_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK
    assert "relectures" in rapport["why"] and "absent" in rapport["why"]
    assert len(rapport["scenarios"]) == 0, \
        "un scénario a été exercé par-dessus un ordre au sort inconnu"
    assert piece["pilot"].gate_calls == 0
    assert rapport["safety"]["armed"] is True


def test_the_withdrawal_verdict_is_rebuilt_from_disk_never_from_memory(
        tmp_path, monkeypatch):
    """CE QUE LE DISQUE PORTE TRANCHE, PAS CE QUE LE PROCESSUS CROIT.

    On fait écrire au témoin un corps de réponse DIFFÉRENT de celui que la
    porte a lu : en mémoire l'issue est exercée, sur le disque elle dit
    qu'un retrait est parti. Publier la valeur mémorisée ferait attester
    par un fichier qui dit le contraire — et c'est le fichier que le
    lecteur relira, pas notre souvenir.
    """
    from openinterests.research.machine import transcript as T
    vrai = T.Recorder._write

    def _ecrit_autre_chose(self, kind, own):
        if kind == "answer" and _repond_a_un_retrait(self, own):
            # LE DISQUE DIT « le retrait est passé », la mémoire dit
            # l'inverse. La chaîne reste valide : c'est bien la même ligne
            # qui est écrite et relue, seul son corps diffère de ce que la
            # porte a lu.
            corps = {"status": "ok", "response": {"type": "withdraw"}}
            own = dict(own, body=corps, body_sha256=T.digest_of(corps))
        return vrai(self, kind, own)

    monkeypatch.setattr(T.Recorder, "_write", _ecrit_autre_chose)
    rapport = _campagne(tmp_path)["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK
    assert "RELUE" in rapport["why"]


def test_a_withdrawal_question_without_its_answer_concludes_nothing(
        tmp_path, monkeypatch):
    """UN `call` SEUL N'ÉTABLIT RIEN. Un arrêt entre la question et la
    réponse laisserait publier une issue dont la moitié seulement est sur
    le disque — et la moitié qui manque est justement celle où l'exchange
    parle."""
    from openinterests.research.machine import transcript as T
    vrai = T.write_durably

    def _la_reponse_n_atteint_pas_le_disque(path, text, *a, **k):
        # L'ENREGISTREUR CROIT AVOIR ÉCRIT — il rend sa ligne, la porte
        # conclut, et le disque ne porte que la question. C'est la fenêtre
        # exacte que la relecture existe pour fermer.
        if '"withdraw"' not in text and "User or API Wallet" in text \
                and "transcript" in str(path):
            return None
        return vrai(path, text, *a, **k)

    monkeypatch.setattr(T, "write_durably",
                        _la_reponse_n_atteint_pas_le_disque)
    rapport = _campagne(tmp_path)["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK
    assert "réponse durable rattachée" in rapport["why"]


def _repond_a_un_retrait(recorder, own) -> bool:
    """Cette réponse répond-elle à la question `withdraw` ?"""
    return any(l.get("seq") == own.get("call_seq")
               and l.get("verb") == "withdraw" for l in recorder._lines)


@pytest.mark.parametrize("statut,classe", [
    ("open", "live"),
    ("triggered", "triggered"),
    ("uneClasseQueLExchangeAInventee", "unclassified"),
])
def test_a_non_terminal_status_never_counts_as_a_resolution(
        tmp_path, statut, classe):
    """UN ORDRE VIVANT, UNE SUITE NON DOCUMENTÉE, UN STATUT HORS TABLE.

    Trois façons de ne pas savoir, et aucune ne règle le sort d'un ordre.
    Les rendre comme une résolution laisserait la campagne enchaîner un
    scénario par-dessus un ordre qui peut encore s'exécuter — et c'est du
    capital le jour où le port est branché.
    """
    class StatutQuiNeRegleRien(ExchangeDouble):
        def _status(self, body):
            reponse = super()._status(body)
            if reponse.get("status") == "order":
                reponse["order"]["status"] = statut
            return reponse

    piece = _campagne(tmp_path, double=StatutQuiNeRegleRien(**_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK, (statut, rapport["why"])
    assert "classe terminale" in rapport["why"], statut
    assert classe in rapport["why"], statut
    assert piece["pilot"].gate_calls == 0
    assert rapport["safety"]["armed"] is True


def test_the_fallback_guard_is_exercised_when_the_attempt_cannot_open(
        tmp_path, monkeypatch):
    """LA BRANCHE DE REPLI, RÉELLEMENT EXERCÉE.

    On fait échouer l'ouverture de la tentative après le désarmement de
    l'opérateur. Rien n'a pu partir — le port n'a jamais existé — mais le
    coupe-circuit ne doit pas rester levé : c'est l'état durable qu'on
    vérifie, dans le journal, et non un raisonnement sur le code.
    """
    from openinterests.research.machine import probe_port as PO
    piece = _campagne(tmp_path)

    def _ouverture_impossible(**_k):
        raise RuntimeError("le port ne se construit pas")

    monkeypatch.setattr(PO, "ProbePort", _ouverture_impossible)
    with pytest.raises(RuntimeError):
        piece["pilot"].run()

    evenements = _events(piece["journal"])
    assert evenements[-1] == "block", evenements
    assert piece["double"].orders == [] and piece["double"].markets == []
    assert piece["pilot"].safety is None, "le repli n'a pas été exercé"


def test_the_published_classification_is_rebuilt_from_the_chain(tmp_path,
                                                                monkeypatch):
    """LA MÉMOIRE PILOTE, LE FICHIER PROUVE.

    On fait écrire au témoin un corps de réponse différent de celui que le
    processus a lu : en mémoire le scénario est établi, sur le disque la
    classe dit autre chose. Publier la valeur mémorisée ferait attester par
    un fichier qui la contredit — et c'est le fichier qu'un lecteur relira.
    """
    from openinterests.research.machine import transcript as T
    vrai = T.Recorder._write
    borne = {"actif": False}

    def _ecrit_une_autre_classe(self, kind, own):
        if kind == "answer" and borne["actif"] \
                and isinstance(own.get("body"), dict) \
                and own["body"].get("status") == "filled":
            corps = dict(own["body"], status="canceled")
            own = dict(own, body=corps, body_sha256=T.digest_of(corps))
        return vrai(self, kind, own)

    original = PL.PROCEDURES["remplissage-clos"]

    def _pendant_remplissage(p, step):
        borne["actif"] = True
        try:
            return original(p, step)
        finally:
            borne["actif"] = False

    monkeypatch.setattr(T.Recorder, "_write", _ecrit_une_autre_classe)
    monkeypatch.setattr(PL, "PROCEDURES", {**PL.PROCEDURES,
                                           "remplissage-clos": _pendant_remplissage})
    rapport = _campagne(tmp_path)["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK
    assert "ne dit pas ce que le processus croit" in rapport["why"]
    assert "remplissage-clos" in rapport["why"]


def test_a_classification_anchored_on_another_identity_is_refused():
    """ET L'ANCRE EST VÉRIFIÉE PAR L'IDENTITÉ. Une réponse rattachée à la
    question d'un autre ordre classerait le scénario sur le voisin."""
    lignes = [
        {"kind": "call", "seq": 1, "verb": "orderStatus",
         "arguments": {"cloid": "0xvoisin"}},
        {"kind": "answer", "seq": 2, "call_seq": 1,
         "body": {"outcome": "accepted", "status": "filled", "oid": 7}},
    ]
    assert PL._category_from_chain(lignes, 2, "0xvoisin") == "executed"
    assert PL._category_from_chain(lignes, 2, "0xlenotre") is None
    assert PL._category_from_chain(lignes, 99, "0xvoisin") is None


def test_the_fallback_arms_even_when_the_journal_file_does_not_exist_yet(
        tmp_path, monkeypatch):
    """ON N'ESQUIVE PAS L'ARMEMENT PARCE QU'ON SUPPOSE QU'IL ÉCHOUERA.

    Le fichier journal disparaît juste avant que l'ouverture de la
    tentative échoue — c'est-à-dire au moment où l'ouverture rate le plus
    tôt, donc là où armer importe le plus. Une version précédente rendait
    `unknown` sans rien tenter dans ce cas : rien n'était faux, tout était
    muet, et le coupe-circuit restait levé.
    """
    from openinterests.research.machine import probe_port as PO
    piece = _campagne(tmp_path)

    def _ouverture_impossible(**_k):
        piece["journal"].unlink()
        raise RuntimeError("le port ne se construit pas")

    monkeypatch.setattr(PO, "ProbePort", _ouverture_impossible)
    with pytest.raises(RuntimeError):
        piece["pilot"].run()

    assert piece["journal"].is_file(), "le journal n'a pas été recréé"
    assert _events(piece["journal"]) == ["block"], _events(piece["journal"])
    assert piece["double"].orders == [] and piece["double"].markets == []


# ============================================================================
# L'ATTENTE BORNÉE — ELLE ATTEND VRAIMENT, ET ELLE S'ARRÊTE VRAIMENT
# ============================================================================

#: LE PLAFOND D'APPELS DÉCLARÉ DANS LE BRIEF. Il est ici pour être TENU :
#: une borne qu'aucun test ne compte est une intention, pas une borne.
#:
#: 120 pour un chemin nominal MESURÉ à 102 sur la doublure, cinq scénarios
#: compris. La marge n'est pas décorative : chaque attente bornée peut
#: coûter jusqu'à six lectures là où le nominal en consomme une ou deux, et
#: un exchange lent dépense cette marge sans rien changer au protocole.
#: Mesuré à 102 sous la transposition R7 du 2026-09-10, puis à 121 avec
#: les lectures que l'addendum 1.7 exige en plus — `openOrders` pour
#: « observé ouvert », la relecture postérieure à l'annulation, les deux
#: sources de fills, la clôture de la concurrence. La marge n'est pas
#: décorative : chaque attente bornée peut coûter jusqu'à six lectures.
PLAFOND_APPELS = 140


def test_the_bounded_wait_pauses_between_reads_with_the_declared_delay(
        tmp_path):
    """LA TEMPORISATION EST RÉELLE, ET SA VALEUR EST CELLE QU'ON ANNONCE.

    L'attente précédente relisait huit fois D'AFFILÉE : huit questions
    posées au même instant, une borne atteinte avant que l'exchange ait pu
    changer d'état. Compter les appels sans lire leur VALEUR laisserait
    passer un `sleep(0)` — qui rendrait la rafale sous un autre nom.

    Et le délai ne suit jamais la dernière lecture : attendre après avoir
    conclu n'allonge que la campagne.
    """
    delais = []
    pilote = _campagne(tmp_path, pause=delais.append)["pilot"]
    etats = iter(["absent", "absent", "live"])
    lectures = []

    def _lire():
        vu = {"category": next(etats)}
        lectures.append(vu)
        return vu

    lu, essai = pilote._wait(_lire, lambda vu: vu["category"] == "live")

    assert essai == 3 and len(lectures) == 3
    assert lu["category"] == "live"
    assert delais == [PL.Pilot.WAIT_DELAY_S] * 2, delais
    assert PL.Pilot.WAIT_DELAY_S == 2.0, "le délai annoncé a bougé"


def test_the_bounded_wait_never_turns_exhaustion_into_a_pass(tmp_path):
    """BORNE ÉPUISÉE = INCONNU, ET L'INCONNU N'EST JAMAIS UN PASS.

    Sur un état qui n'évolue jamais : exactement `READS_MAX` lectures, un
    second membre `None` — jamais un numéro d'essai qui ferait croire
    qu'une lecture a accepté —, et la porte de statut ARRÊTE la campagne.
    """
    delais = []
    pilote = _campagne(tmp_path, pause=delais.append)["pilot"]
    lectures = []

    def _immobile():
        lectures.append(1)
        return {"category": "absent"}

    lu, essai = pilote._wait(_immobile, lambda vu: vu["category"] != "absent")

    assert essai is None, "l'épuisement s'est fait passer pour une réussite"
    assert lu["category"] == "absent"
    assert len(lectures) == PL.Pilot.READS_MAX == 6
    assert len(delais) == PL.Pilot.READS_MAX - 1

    pilote._status = lambda cloid: {"category": "absent"}
    with pytest.raises(PL._Blocked) as leve:
        pilote._status_until_indexed("0xabc")
    assert "relectures" in str(leve.value)


def test_the_nominal_campaign_stays_under_the_declared_call_ceiling(tmp_path):
    """LE PLAFOND D'APPELS EST COMPTÉ, PAS ESTIMÉ.

    La table du brief était devinée : elle oubliait que chaque ouverture
    coûte DEUX lectures de prix — le pilote dimensionne, puis le port
    relit avant d'envoyer —, que la mise à plat lit les ordres ouverts et
    que la porte de retrait lit le solde. Un chiffre que rien ne compte
    dérive dès la première lecture ajoutée.
    """
    piece = _campagne(tmp_path)
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.RUN, rapport["why"]
    double = piece["double"]
    appels = (len(double.bodies) + len(double.orders) + len(double.markets)
              + len(double.cancels) + len(double.withdrawals))
    assert appels <= PLAFOND_APPELS, (
        f"{appels} appels pour le chemin nominal, plafond {PLAFOND_APPELS} — "
        f"réviser la borne du brief avant de la dépasser")
    assert appels > 0, "aucun appel : la campagne n'a rien exercé"


def test_a_position_that_survives_the_close_stops_the_campaign(tmp_path):
    """« UNKNOWN N'EST JAMAIS FLAT », ET UNE POSITION QUI RESTE ARRÊTE.

    L'attente de position nulle lit le champ `net` — le seul que le
    lecteur gelé de L2 publie. Une première écriture interrogeait `qty`,
    un champ qui n'existe pas : `positions` avait beau porter une position
    ouverte, l'attente concluait « plat » du premier coup. Ce test tombe
    si ce champ est repris, parce qu'alors la campagne ne s'arrêterait
    plus sur une exposition survivante.
    """
    class SortieSansEffet(ExchangeDouble):
        """La clôture reduce-only est acquittée et ne réduit rien."""

        def market_open(self, coin, buys, qty, px, slippage, cloid=None,
                        reduce_only=False):
            reponse = super().market_open(coin, buys, qty, px, slippage,
                                          cloid=cloid,
                                          reduce_only=reduce_only)
            self.position -= qty * (1 if buys else -1)
            return reponse

    piece = _campagne(tmp_path, double=SortieSansEffet(**_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK
    assert "non nulle" in rapport["why"], rapport["why"]


# ============================================================================
# TROIS REJETS D'ENTRÉE, TROIS ACTIONS D'OPÉRATEUR
# ============================================================================

def test_an_unmatched_crossing_order_is_not_measured_never_a_stop(tmp_path):
    """L'`Ioc` N'A TROUVÉ PERSONNE — une réponse, pas un doute, pas une
    propriété contredite : rien n'a été mesuré (§2ter.5), les trois faits
    du chemin sont NON MESURÉS et la campagne continue. Négatif
    ordonnerait un retour en conception pour un carnet vide."""
    sonde = _probe()
    traversant = sonde.plan[
        R.SCENARIOS.index("remplissage-clos")]["intentions"][0]["cloid"]
    piece = _campagne(tmp_path, probe=sonde, double=ExchangeDouble(
        **_scene(script=_trace(sonde), unmatched={traversant})))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    par_nom = {r["scenario"]: r for r in rapport["scenarios"]}
    vu = par_nom["remplissage-clos"]
    assert vu["class"] == PL.NOT_MEASURED
    assert vu["facts"] == {"C1-exécutable": PL.NOT_MEASURED,
                           "C2": PL.NOT_MEASURED,
                           "C4-après-fill": PL.NOT_MEASURED}
    assert "contrepartie" in vu["observed"]["not_measured"]
    assert rapport["facts"]["C2"] == PL.NOT_MEASURED
    # LES AUTRES CHEMINS ONT TOURNÉ. C'est ce qui distingue un résultat
    # d'un arrêt : sans cela, le test dirait « la campagne n'a pas planté »
    # d'une campagne qui n'aurait rien mesuré.
    assert par_nom["repos-annule"]["class"] == PL.ESTABLISHED
    assert par_nom["flat"]["class"] == PL.ESTABLISHED


class _SansMarge(ExchangeDouble):
    """Marge insuffisante — sur tous les `cloid`, ou les seuls nommés."""

    def __init__(self, *a, refusees=None, **kw):
        super().__init__(*a, **kw)
        self._refusees = refusees

    def order(self, coin, buys, qty, px, kind, cloid=None,
              reduce_only=False):
        if self._refusees is None or cloid in self._refusees:
            self.orders.append({"coin": coin, "cloid": cloid})
            self.calls.append(("order", cloid))
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Insufficient margin to place "
                                       "order."}]}}}
        return super().order(coin, buys, qty, px, kind, cloid=cloid,
                             reduce_only=reduce_only)


def test_an_insufficient_margin_rejection_under_a_kept_ack_is_not_measured(
        tmp_path):
    """LA MARGE INSUFFISANTE SE DIT, ET LA CAMPAGNE CONTINUE : un compte
    à financer, ni un défaut du code ni un carnet vide. Rien n'est parti,
    le fait est NON MESURÉ avec son motif, les autres chemins tournent."""
    sonde = _probe()
    repos = sonde.plan[R.SCENARIOS.index("repos-annule")]["intentions"][0]
    piece = _campagne(tmp_path, probe=sonde, double=_SansMarge(
        refusees={repos["cloid"]}, **_scene(script=_trace(sonde))))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    par_nom = {r["scenario"]: r for r in rapport["scenarios"]}
    vu = par_nom["repos-annule"]
    assert vu["class"] == PL.NOT_MEASURED
    assert vu["facts"] == {"C1-repos": PL.NOT_MEASURED}
    assert "MARGE INSUFFISANTE" in vu["observed"]["not_measured"]
    assert "financer" in vu["observed"]["not_measured"]
    assert "stop" not in vu
    assert len(rapport["scenarios"]) == len(R.SCENARIOS)
    assert par_nom["repos-accuse-perdu"]["class"] == PL.ESTABLISHED


def test_an_entry_rejection_under_a_discarded_ack_is_published_then_stops(
        tmp_path):
    """SOUS UN ACCUSÉ JETÉ, LE REJET À L'ENTRÉE IMMOBILISE LE COIN : le
    pilote lit le motif dans l'`answer` du témoin, PUBLIE le fait non
    mesuré, puis s'arrête (addendum 1.7 §4.2)."""
    sonde = _probe()
    perdu = sonde.plan[R.SCENARIOS.index("repos-accuse-perdu")][
        "intentions"][0]
    piece = _campagne(tmp_path, probe=sonde, double=_SansMarge(
        refusees={perdu["cloid"]}, **_scene(script=_trace(sonde))))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK
    assert "accusé jeté" in rapport["why"] and "financer" in rapport["why"]
    par_nom = {r["scenario"]: r for r in rapport["scenarios"]}
    assert par_nom["repos-annule"]["class"] == PL.ESTABLISHED
    vu = par_nom["repos-accuse-perdu"]
    assert vu["class"] == PL.NOT_MEASURED and vu["stop"]
    assert set(vu["facts"].values()) == {PL.NOT_MEASURED}
    assert "remplissage-clos" not in par_nom, \
        "un scénario a été exercé par-dessus un coin immobilisé"
    assert rapport["safety"]["armed"] is True
    # LES FAITS JAMAIS EXERCÉS SONT NON MESURÉS À PLAT, jamais établis.
    assert rapport["facts"]["C1-repos"] == PL.ESTABLISHED
    for jamais_exerce in ("C1-exécutable", "C2", "C4-après-fill",
                          "C4-concurrence", "sonde de mise à plat §2ter.2.6"):
        assert rapport["facts"][jamais_exerce] == PL.NOT_MEASURED, jamais_exerce
    # SANS L'ATTENTE BORNÉE : les relectures qui restent sont celles de la
    # mise à plat de L2, qui neutralise l'intention indéterminée.
    relectures = [c for c in piece["double"].calls
                  if c == ("orderStatus", perdu["cloid"])]
    assert len(relectures) < PL.Pilot.READS_MAX, relectures


# ============================================================================
# C4-CONCURRENCE — AUCUNE BARRIÈRE D'OBSERVATION ENTRE LES DEUX APPELS
# ============================================================================

def _fenetre(double, cloid):
    """Ce qui s'est passé ENTRE l'envoi de `cloid` et son annulation."""
    suite = [v for v, c in double.calls if c == cloid]
    assert "order" in suite and "cancel" in suite, suite
    debut = next(i for i, (v, c) in enumerate(double.calls)
                 if (v, c) == ("order", cloid))
    fin = next(i for i, (v, c) in enumerate(double.calls)
               if (v, c) == ("cancel", cloid) and i > debut)
    return double.calls[debut + 1:fin]


def test_nothing_is_observed_between_the_place_and_the_cancel(tmp_path):
    """« AU MÊME INSTANT » EST OPÉRATIONNEL, PAS TEMPOREL.

    Le pilote est séquentiel et le restera : aucun thread, aucun `asyncio`,
    aucune capacité de concurrence nouvelle. Ce que §2ter.5 exige n'est pas
    la simultanéité de deux appels — c'est qu'AUCUNE BARRIÈRE
    D'OBSERVATION ne s'intercale entre eux : ni `orderStatus`, ni fills, ni
    position, ni attente, ni `sleep`.

    Le test le lit sur la CHRONOLOGIE de la doublure, pas sur des
    compteurs : compter les appels dirait combien, jamais dans quel ordre.
    Il tombe dès qu'une lecture est insérée entre les deux lignes — c'est
    exactement ce que la seconde moitié du test provoque.
    """
    piece = _campagne(tmp_path)
    sonde = piece["probe"] if "probe" in piece else _probe()
    cloid = sonde.plan[R.SCENARIOS.index("concurrence")]["intentions"][0][
        "cloid"]
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    assert _fenetre(piece["double"], cloid) == [], \
        "une observation s'est intercalée entre l'envoi et son annulation"


def test_an_observation_slipped_between_the_two_calls_is_caught(
        tmp_path, monkeypatch):
    """LE GARDE-FOU DU TEST PRÉCÉDENT.

    Un test qui n'échoue jamais ne protège rien. On insère ici la lecture
    que la procédure s'interdit, et la fenêtre cesse d'être vide : sans
    cette moitié, « rien entre les deux » pourrait être vrai par accident
    — par exemple si la procédure n'envoyait jamais d'annulation.
    """
    original = PL.PROCEDURES["concurrence"]

    def _avec_une_lecture(pilot, step):
        vrai = pilot._cancel

        def _observe_avant(cloid, **kw):
            pilot._status(cloid)          # LA barrière interdite
            return vrai(cloid, **kw)

        pilot._cancel = _observe_avant
        try:
            return original(pilot, step)
        finally:
            pilot._cancel = vrai

    monkeypatch.setattr(PL, "PROCEDURES",
                        {**PL.PROCEDURES, "concurrence": _avec_une_lecture})
    piece = _campagne(tmp_path)
    cloid = _probe().plan[R.SCENARIOS.index("concurrence")]["intentions"][0][
        "cloid"]
    piece["pilot"].run()

    assert _fenetre(piece["double"], cloid) != [], \
        "la lecture insérée n'a pas été vue : le test précédent ne prouve rien"


@pytest.mark.parametrize("scene,attendu", [
    (["nothing", "cancel_answered_error"], "rejected"),
    (["nothing", "cancel_answered_success"], "accepted"),
])
def test_the_cancel_answer_decides_nothing_in_either_ordering(
        tmp_path, scene, attendu):
    """LES DEUX ORDONNANCEMENTS POSSIBLES CÔTÉ EXCHANGE.

    L'annulation peut arriver après le fill — erreur documentée — ou être
    acquittée. §2ter.5 dit « quelle que soit la réponse » : dans les deux
    cas ce sont `orderStatus`, les fills et la position qui concluent, et
    le scénario est ÉTABLI de la même façon. Le test tombe si la réponse
    du `cancel` remonte dans le prédicat.
    """
    piece = _campagne(tmp_path,
                      trace={**TRACE, "concurrence": list(scene)})
    rapport = piece["pilot"].run()

    par_nom = {r["scenario"]: r for r in rapport["scenarios"]}
    vu = par_nom["concurrence"]
    assert vu["observed"]["cancel"] == attendu, vu
    assert vu["class"] == PL.ESTABLISHED, vu
    assert vu["observed"]["category"] in PL.TERMINAL_STATUS, vu


# ============================================================================
# LES DEUX LECTURES QUI CONCLUENT C4-CONCURRENCE — ET LEURS GARDES
# ============================================================================

def _pendant_la_concurrence(monkeypatch, effet):
    """Déclencher `effet` au moment précis où `concurrence` s'exécute.

    Rendre la lecture inexploitable POUR TOUTE la campagne bloquerait bien
    avant — sur un scénario antérieur — et le test dirait « ça bloque »
    d'un garde qu'il n'a jamais atteint. C'est la différence entre un test
    discriminant et un test qui se croit vert.
    """
    original = PL.PROCEDURES["concurrence"]

    def _arme(pilot, step):
        effet(True)
        try:
            return original(pilot, step)
        finally:
            effet(False)          # les scénarios suivants lisent normalement

    monkeypatch.setattr(PL, "PROCEDURES",
                        {**PL.PROCEDURES, "concurrence": _arme})


def test_an_unreadable_position_blocks_the_concurrency_scenario(
        tmp_path, monkeypatch):
    """« POSITION INDÉTERMINÉE PRODUIT BLOCK » — et c'est prouvé, pas
    seulement écrit.

    La position n'entre pas dans le prédicat booléen : son garde est la
    LEVÉE de `_position_now`. Un garde que rien n'exerce est vacant, et la
    revue avait raison de l'exiger. Ce test tombe si la levée disparaît.
    """
    double = ExchangeDouble(**_scene(script=_trace(_probe())))
    _pendant_la_concurrence(
        monkeypatch, lambda arme: setattr(double, "_unreadable", arme))
    piece = _campagne(tmp_path, double=double)

    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK
    assert "position indéterminée" in rapport["why"], rapport["why"]
    # ET LA CAMPAGNE EST ALLÉE JUSQUE-LÀ. Sans ce constat, un blocage
    # antérieur rendrait le test vert sans avoir atteint le garde.
    par_nom = {r["scenario"] for r in rapport["scenarios"]}
    assert "remplissage-clos" in par_nom, par_nom


def test_an_unreadable_fills_answer_blocks_the_concurrency_scenario(
        tmp_path, monkeypatch):
    """LE MÊME GARDE, SUR L'AUTRE LECTURE. Une réponse d'exécutions
    illisible est un inconnu : elle arrête. Aucun test existant ne
    l'exerçait — celui de l'état illisible bloque sur la position, bien
    avant, et ne discrimine donc pas ce garde-ci."""
    class FillsIllisibles(ExchangeDouble):
        casse = False

        def __call__(self, body):
            # SEUL `userFillsByTime` EST CASSÉ. Le transport gelé fond la
            # position et `userFills` dans UNE lecture : casser celle-là
            # rendrait la position indéterminée, et le test bloquerait sur
            # l'autre garde en croyant tenir celui-ci.
            if self.casse and body.get("type") == "userFillsByTime":
                self.bodies.append(body.get("type"))
                return {"erreur": "réponse hors forme"}
            return super().__call__(body)

    double = FillsIllisibles(**_scene(script=_trace(_probe())))
    _pendant_la_concurrence(
        monkeypatch, lambda arme: setattr(double, "casse", arme))
    piece = _campagne(tmp_path, double=double)

    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK
    assert "ne se relisent pas" in rapport["why"], rapport["why"]


def test_executed_without_a_retrievable_fill_is_never_established(
        tmp_path, monkeypatch):
    """`executed` SANS EXÉCUTION RETROUVÉE N'EST PAS UNE MESURE.

    L'index des exécutions reste vide alors que `orderStatus` range l'ordre
    dans la classe *Exécuté*. Après l'attente bornée, le scénario est FAUX
    — jamais établi — et la campagne CONTINUE : l'exchange a le droit de
    différer son index, ce n'est pas un inconnu.

    Un terminal NON exécuté, lui, conclut avec zéro exécution : c'est le
    cas des deux chemins de repos, et rien ici ne leur impose un fill.
    """
    class IndexVide(ExchangeDouble):
        vide = False

        def __call__(self, body):
            if self.vide and body.get("type") == "userFillsByTime":
                self.bodies.append(body.get("type"))
                return []
            return super().__call__(body)

    double = IndexVide(**_scene(script=_trace(_probe())))
    _pendant_la_concurrence(monkeypatch,
                            lambda arme: setattr(double, "vide", arme))
    piece = _campagne(tmp_path, double=double)

    rapport = piece["pilot"].run()

    par_nom = {r["scenario"]: r for r in rapport["scenarios"]}
    vu = par_nom["concurrence"]
    assert vu["observed"]["category"] == "executed", vu
    assert vu["class"] == PL.NEGATIVE, vu
    assert vu["observed"]["fills_reads"] == PL.Pilot.READS_MAX, vu
    # LA CAMPAGNE CONTINUE : un index en retard n'est pas un inconnu.
    assert len(rapport["scenarios"]) == len(R.SCENARIOS)
    # ET LES CHEMINS DE REPOS CONCLUENT SANS FILL, comme R7 le permet.
    assert par_nom["repos-annule"]["class"] == PL.ESTABLISHED


# ============================================================================
# LA PRÉCONDITION DE MODE — ADDENDUM 1.6
# ============================================================================
#
# LES LECTURES DE MODE SONT CONSOMMÉES DANS CET ORDRE : la prélecture non
# témoignée (1), la relecture témoignée d'après genèse (2), celle d'avant la
# porte de retrait (3), celle de sa clôture (4). Une suite `modes` place donc
# la divergence exactement où le test l'annonce.

def test_a_mode_other_than_the_admitted_one_refuses_before_anything(tmp_path):
    """UN COMPTE UNIFIÉ NE S'OUVRE PAS, et rien n'est écrit.

    Sur ce mode, `withdrawable` vaut zéro alors que le collatéral existe :
    la porte de §6.2 tournerait sans pouvoir rien retenir. Le refus tombe
    AVANT la tentative — aucun répertoire, aucun fichier, aucun appel — et
    c'est ce que la seconde moitié du test vérifie.
    """
    piece = _campagne(tmp_path, double=ExchangeDouble(
        **_scene(script=_trace(_probe()), modes=("unifiedAccount",))))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.NOT_RUN
    assert "unifiedAccount" in rapport["why"], rapport["why"]
    assert "disabled" in rapport["why"], "la valeur attendue n'est pas dite"
    assert piece["pilot"].directory is None, "une tentative a été ouverte"
    assert not piece["attempts"].exists(), "un répertoire a été écrit"
    assert piece["double"].orders == [], "un ordre est parti malgré le refus"


def test_an_unreadable_mode_refuses_and_is_not_the_same_branch(tmp_path):
    """NE PAS SAVOIR N'EST PAS SAVOIR QUE C'EST BON.

    Une réponse hors forme n'est pas un mode. Elle refuse — et par un
    chemin distinct du mauvais mode, parce que l'action de l'opérateur
    diffère : recommencer la lecture, pas changer le compte.
    """
    class ModeHorsForme(ExchangeDouble):
        def __call__(self, body):
            if body.get("type") == "userAbstraction":
                self.bodies.append("userAbstraction")
                return {"pas": "une chaîne"}
            return super().__call__(body)

    piece = _campagne(tmp_path, double=ModeHorsForme(**_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.NOT_RUN
    assert "forme inattendue" in rapport["why"], rapport["why"]
    assert piece["pilot"].directory is None


def test_an_agent_attached_elsewhere_refuses_and_case_does_not_matter(
        tmp_path):
    """LE RATTACHEMENT SE COMPARE SUR DES ADRESSES NORMALISÉES.

    Deux écritures de la même adresse SONT la même adresse : une casse
    différente reste reconnue. Une AUTRE adresse, elle, refuse. Sans la
    normalisation, le premier cas passerait pour un agent non rattaché.
    """
    autre = "0x" + "11" * 20
    piece = _campagne(tmp_path, double=ExchangeDouble(**_scene(
        script=_trace(_probe()),
        agent_role={"role": "agent", "data": {"user": autre}})))
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.NOT_RUN
    assert "agent rattaché" in rapport["why"], rapport["why"]
    assert piece["pilot"].directory is None

    # LA MÊME ADRESSE, ÉCRITE AUTREMENT, RESTE LA MÊME.
    piece = _campagne(tmp_path / "casse", double=ExchangeDouble(**_scene(
        script=_trace(_probe()),
        agent_role={"role": "agent", "data": {"user": ACCOUNT.upper()}})))
    assert piece["pilot"].run()["verdict"] == PL.RUN


@pytest.mark.parametrize("suite,quand", [
    (("disabled", "disabled", "unifiedAccount"), "avant la porte"),
    (("disabled", "disabled", "disabled", "unifiedAccount"), "à la clôture"),
])
def test_a_mode_that_moves_under_the_gate_blocks(tmp_path, suite, quand):
    """UN COMPTE QUI CHANGE SOUS LA PORTE N'EST PLUS CELUI QU'ON MESURE.

    Deux relectures, deux branches : supprimer celle d'avant la porte et
    supprimer celle de la clôture ne sont pas la même faute, donc pas le
    même test. Après l'ouverture, l'issue est BLOCK — jamais PASS.
    """
    piece = _campagne(tmp_path, double=ExchangeDouble(
        **_scene(script=_trace(_probe()), modes=suite)))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK, quand
    assert "unifiedAccount" in rapport["why"], rapport["why"]
    assert rapport["safety"]["armed"] is True, "le coupe-circuit n'est pas armé"


def test_the_report_publishes_only_what_the_transcript_carries(tmp_path):
    """LE RAPPORT NE CONNAÎT PAS CES VALEURS — IL LES RELIT.

    Une valeur d'exchange qui deviendrait un fait local déclaré depuis la
    mémoire serait invérifiable. On altère donc la mémoire du pilote APRÈS
    la campagne : le rapport continue de publier ce que le transcript
    porte, et les `seq` qu'il cite désignent des lignes qui existent.
    """
    piece = _campagne(tmp_path)
    pilote = piece["pilot"]
    rapport = pilote.run()
    assert rapport["verdict"] == PL.RUN, rapport["why"]

    # L'ADRESSE DU COMPTE RESTE UNE CHAÎNE, ET ELLE RESTE CELLE DE LA
    # SONDE. Une seconde clé `account` l'avait écrasée : le rapport
    # annonçait un dictionnaire de lectures là où un lecteur attend une
    # adresse, et personne ne l'aurait vu avant de relire un rapport réel.
    assert rapport["account"] == piece["probe"].account
    assert isinstance(rapport["account"], str)
    compte = rapport["account_checks"]
    assert set(compte) == {"modes", "roles"}, sorted(compte)
    assert len(compte["modes"]) == 3, "les trois relectures ne sont pas là"
    assert {m["value"] for m in compte["modes"]} == {"disabled"}
    assert compte["roles"] and compte["roles"][0]["role"] == "agent"

    # LES `seq` DÉSIGNENT DE VRAIES LIGNES, et rien d'autre.
    seqs = {l.get("seq") for l in PL._lines_of(pilote.directory)}
    for vu in compte["modes"] + compte["roles"]:
        assert vu["seq"] in seqs, vu

    # ET LA MÉMOIRE NE PEUT PLUS RIEN CHANGER : la prélecture est
    # saccagée, le rapport reconstruit du disque ne bouge pas.
    pilote._preread = {"mode": "SACCAGÉ", "of": "0xdead", "why": ""}
    encore = pilote._verdict([], rapport["withdrawal"], None,
                             rapport["safety"], _autorisation(piece["probe"]))
    assert encore["account_checks"] == compte, \
        "une valeur est remontée de la mémoire"
    assert encore["account"] == piece["probe"].account, \
        "l'adresse du compte a été écrasée par les lectures"


@pytest.mark.parametrize("rendu", ["agent", ["agent"], {"data": "pas un dict"}])
def test_a_malformed_role_refuses_without_dereferencing_it(tmp_path, rendu):
    """UNE CHAÎNE, UNE LISTE, UN DICTIONNAIRE MAL FORMÉ : aucun n'est un rôle.

    Et le message de refus ne déréférence QUE ce qui est un dictionnaire.
    Une première écriture appelait `.get()` sur la valeur lue pour DIRE le
    rôle : sur une chaîne, elle levait une `AttributeError` nue — au moment
    précis où l'on essaie d'expliquer un refus, et donc là où l'on a le
    moins de chances de comprendre ce qui s'est passé.
    """
    piece = _campagne(tmp_path, double=ExchangeDouble(
        **_scene(script=_trace(_probe()), agent_role=rendu)))

    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.NOT_RUN
    assert "agent" in rapport["why"], rapport["why"]
    assert piece["pilot"].directory is None, "une tentative a été ouverte"
    assert not piece["attempts"].exists(), "un fichier a été écrit"


# ============================================================================
# L'ADRESSE DE L'AGENT, ET LA FERMETURE DU DÉSARMEMENT
# ============================================================================

class _ReseauInterdit(AssertionError):
    """Un transport réseau tenté dans un test qui se dit hors réseau."""


def _interdire_les_sockets(monkeypatch) -> list:
    """LA DOUBLURE RÉSEAU STRICTE, au niveau le plus bas : toute connexion
    socket tentée est notée PUIS refusée, en nommant sa cible. Rien ne part,
    et rien ne se dégrade en valeur plausible."""
    tentatives = []

    def _refuser(*args, **_kwargs):
        tentatives.append(repr(args[-1] if args else None))
        raise _ReseauInterdit(f"connexion réseau tentée : {args!r}")

    monkeypatch.setattr(socket, "create_connection", _refuser)
    monkeypatch.setattr(socket.socket, "connect", _refuser)
    return tentatives


@pytest.fixture
def sans_reseau(monkeypatch):
    """HORS RÉSEAU, PROUVÉ ET NON AFFIRMÉ (issue #501).

    Le constructeur du SDK passe par `API.post` avant toute socket : ce
    point d'entrée est refusé en premier, les sockets ensuite. Au démontage,
    AUCUNE tentative ne doit avoir eu lieu — même une que le SDK aurait
    avalée.
    """
    from hyperliquid.api import API
    tentatives = _interdire_les_sockets(monkeypatch)

    def _post_refuse(self, url_path, payload=None):
        tentatives.append(f"{self.base_url}{url_path} {payload!r}")
        raise _ReseauInterdit(f"POST tenté : {self.base_url}{url_path} {payload!r}")

    monkeypatch.setattr(API, "post", _post_refuse)
    yield tentatives
    assert tentatives == [], f"transport réseau tenté : {tentatives}"


def test_a_future_network_attempt_fails_the_offline_test_explicitly(monkeypatch):
    """La doublure elle-même : une connexion vers Hyperliquid échoue en le
    disant, au lieu de partir. Sans le SDK, pour tourner dans la suite
    ordinaire."""
    tentatives = _interdire_les_sockets(monkeypatch)
    with pytest.raises(_ReseauInterdit, match="api.hyperliquid-testnet.xyz"):
        socket.create_connection(("api.hyperliquid-testnet.xyz", 443))
    assert tentatives


def _exchange_reel(compte):
    """LE VRAI OBJET DU SDK, construit HORS RÉSEAU.

    La clé est JETABLE et ne désigne aucun compte réel. Le constructeur
    d'`Exchange` ne parle à personne PARCE QU'il reçoit ses métadonnées :
    sans `meta` ni `spot_meta`, il les demande à `/info` (issue #501). Vides,
    elles suffisent — ces tests ne lisent aucune correspondance d'actif — et
    `sans_reseau` fait tomber le test si un appel revenait. Une doublure ne
    prouve jamais la forme de l'objet qu'elle double — c'est précisément ce
    qui a laissé passer le défaut que cette tranche corrige.

    LES IMPORTS SONT OBLIGATOIRES. Un `importorskip` rendrait ces tests
    facultatifs : ils seraient SAUTÉS là où la dépendance manque, et le
    job resterait vert — exactement la forme de test vacant qui a laissé
    passer l'incident. Une dépendance absente doit les faire ÉCHOUER.
    Leur exclusion, quand elle est légitime, vient du harnais qui les
    désélectionne par leur marqueur, jamais d'un import qui abdique.
    """
    from eth_account import Account
    from hyperliquid.exchange import Exchange
    return Exchange(Account.from_key("0x" + "11" * 32),
                    "https://api.hyperliquid-testnet.xyz",
                    meta={"universe": []},
                    spot_meta={"tokens": [], "universe": []},
                    account_address=compte)


@pytest.mark.sdk_contract
def test_the_agent_address_comes_from_the_real_sdk_wallet(sans_reseau):
    """LA FORME RÉELLE, ET PAS CELLE QU'ON AURAIT SOUHAITÉE.

    `getattr(Exchange, "address")` vaut `None` : c'est ce qui a fait rendre
    `NOT_RUN` à la campagne du 2026-09-11. L'adresse de l'agent est celle
    du WALLET. Ce test tombe si l'on y revient.
    """
    from openinterests.research.machine.wiring import Wiring
    compte = "0x" + "c2" * 20
    ex = _exchange_reel(compte)
    cablage = Wiring(network="testnet", account_address=compte, signer=ex,
                     http=lambda body: {})

    assert getattr(ex, "address", None) is None, \
        "le SDK expose désormais `address` : ce test ne prouve plus rien"
    assert cablage.agent_address() == ex.wallet.address


@pytest.mark.sdk_contract
def test_the_account_address_is_never_taken_for_the_agent(sans_reseau):
    """`account_address` EST LE COMPTE MAÎTRE, pas l'agent.

    Les confondre ferait comparer le compte à lui-même, et le contrôle de
    rattachement passerait TOUJOURS — un garde qui ne garde rien.
    """
    from openinterests.research.machine.wiring import Wiring
    compte = "0x" + "c2" * 20
    ex = _exchange_reel(compte)
    cablage = Wiring(network="testnet", account_address=compte, signer=ex,
                     http=lambda body: {})

    assert cablage.agent_address() != ex.account_address
    assert cablage.agent_address() != compte


@pytest.mark.parametrize("signataire,pourquoi", [
    (object(), "aucun `wallet`"),
    (type("SansAdresse", (), {"wallet": object()})(), "`wallet` sans adresse"),
])
def test_a_signer_without_the_shape_yields_no_address(signataire, pourquoi):
    """UNE ADRESSE ABSENTE NE SE REMPLACE PAS PAR UNE VALEUR PLAUSIBLE.

    Deux branches distinctes : la forme manque, ou elle est là et le fait
    n'y est pas. Le câblage rend `None` ; c'est l'appelant qui refuse.
    """
    from openinterests.research.machine.wiring import Wiring
    cablage = Wiring(network="testnet", account_address="0x" + "c2" * 20,
                     signer=signataire, http=lambda body: {})

    assert cablage.agent_address() is None, pourquoi


def test_the_double_has_no_direct_address_attribute():
    """AUCUN RACCOURCI ARTIFICIEL. La doublure porte un `wallet`, comme
    l'objet réel — pas un `address` direct qui ferait passer un test là où
    la production échoue. Ce test tombe si le raccourci réapparaît."""
    double = ExchangeDouble(**_scene())
    assert not hasattr(double, "address"), \
        "la doublure a repris une forme que l'exchange ne rend pas"
    assert double.wallet.address == AGENT


def test_a_refused_preread_after_the_disarm_rearms(tmp_path):
    """LE DÉSARMEMENT SE REFERME, MÊME QUAND RIEN N'A ÉTÉ OUVERT.

    La campagne du 2026-09-11 a rendu `NOT_RUN` avant toute ouverture et a
    laissé le journal désarmé : une autorisation vivante derrière un refus.
    Ici le refus réarme AVANT de rendre la main, et la seconde invocation
    est refusée d'elle-même — sans nouveau désarmement, rien ne repart.
    """
    piece = _campagne(tmp_path, double=ExchangeDouble(
        **_scene(script=_trace(_probe()), modes=("unifiedAccount",))))

    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.NOT_RUN
    assert piece["pilot"].directory is None
    assert not piece["attempts"].exists(), "un répertoire a été écrit"
    assert piece["double"].orders == [] and piece["double"].markets == []
    assert _events(piece["journal"])[-1] == "block", _events(piece["journal"])

    # SECONDE INVOCATION : le coupe-circuit est armé, et c'est LUI qui
    # refuse — pas la prélecture, qui n'est même plus atteinte.
    encore = _campagne(tmp_path, desarme=False, double=ExchangeDouble(
        **_scene(script=_trace(_probe()))))["pilot"].run()
    assert encore["verdict"] == PL.NOT_RUN
    assert "désarmement" in encore["why"], encore["why"]


def test_a_signer_that_raises_after_the_disarm_also_rearms(tmp_path):
    """CE QUI LÈVE REFERME AUSSI.

    Dériver le signataire peut rendre `TransportUnavailable` — rien n'a été
    demandé à l'exchange, mais le désarmement, lui, a été accepté. Une
    exception qui traverse sans réarmer laisserait exactement l'état que
    cette tranche corrige. Branche distincte du refus de prélecture :
    l'une rend, l'autre lève.
    """
    from openinterests.research.machine.hl_transport import TransportUnavailable

    class _WalletQuiLeve:
        """Le portefeuille n'est pas là, et le DIRE lève — comme le vrai
        transport quand la clé manque : rien n'a été demandé à l'exchange."""

        def __getattr__(self, nom):
            raise TransportUnavailable("aucune clé — rien n'a été demandé")

    piece = _campagne(tmp_path, double=ExchangeDouble(
        **_scene(script=_trace(_probe()))))
    piece["double"].wallet = _WalletQuiLeve()

    with pytest.raises(TransportUnavailable):
        piece["pilot"].run()

    assert piece["pilot"].directory is None
    assert not piece["attempts"].exists()
    assert piece["double"].orders == [] and piece["double"].bodies == []
    assert _events(piece["journal"])[-1] == "block", _events(piece["journal"])


def test_the_dry_run_does_not_consume_the_disarm(tmp_path):
    """L'ENCHAÎNEMENT DOCUMENTÉ TIENT : désarmement, répétition, campagne.

    Un essai à blanc qui réarmerait rendrait la campagne suivante
    impossible sans un second désarmement — il transformerait une
    répétition en consommation. Après lui, le dernier événement reste
    `unblock` ; après le run réel, il devient `block`.
    """
    piece = _campagne(tmp_path, dry_run=True)
    sec = piece["pilot"].run()

    assert sec["verdict"] == PL.NOT_RUN and sec["authorized"] is True
    assert _events(piece["journal"])[-1] == "unblock", \
        "l'essai à blanc a consommé le désarmement"

    #: UNE SEULE CAMPAGNE, ET SON IDENTITÉ EST PARTAGÉE EXPLICITEMENT.
    #:
    #: Sans ce partage, chaque `_campagne` fabriquait sa propre sonde, et
    #: `Probe.run` vaut `f"{network}-{int(now())}"` (`probe.py:287`) : deux
    #: appels séparés par une frontière de SECONDE portaient deux identités.
    #: Le désarmement enregistré sous la première ne nommait alors plus la
    #: seconde, et le produit refusait — CORRECTEMENT : « une autorisation
    #: ne se recycle pas ». Le montage courait contre l'horloge, environ
    #: trois fois sur cent, et ce qu'il mesurait n'était pas ce qu'il
    #: prétendait mesurer.
    #:
    #: Rien n'est exclu ni toléré : la garantie « un désarmement d'une
    #: autre campagne n'est pas recyclé » reste tenue, ailleurs et
    #: entièrement, par `test_an_unblock_naming_another_campaign_is_not_
    #: recycled`.
    reel = _campagne(tmp_path, desarme=False,
                     probe=piece["probe"])["pilot"].run()
    assert reel["verdict"] in (PL.RUN, PL.BLOCK, PL.NOT_RUN)
    assert _events(piece["journal"])[-1] == "block", \
        "le chemin réel n'a pas refermé le désarmement"


def test_the_dry_run_and_the_real_one_are_one_campaign_across_a_second(
        tmp_path):
    """LA FRONTIÈRE DE SECONDE EST IMPOSÉE, PAS ATTENDUE.

    Attendre qu'elle tombe au hasard, c'est ce que faisait l'ancien
    montage — et il tombait trois fois sur cent sans qu'on sache pourquoi.
    Ici l'horloge est FOURNIE et saute délibérément d'une seconde entre les
    deux sondes : la scène joue à tous les coups le cas qui cassait.

    Ce qu'elle établit : l'identité partagée tient le franchissement, et
    deux identités construites de part et d'autre en produiraient bien deux
    — donc la cause diagnostiquée est la bonne, pas une supposition.
    """
    instants = iter([1_000_000_000.4, 1_000_001_001.6])
    avant = _probe(now=lambda: next(instants))
    apres = _probe(now=lambda: next(instants))
    assert avant.run != apres.run, \
        "le franchissement n'a pas été imposé : la scène serait vide"

    piece = _campagne(tmp_path, dry_run=True, probe=avant)
    assert piece["pilot"].run()["authorized"] is True
    assert _events(piece["journal"])[-1] == "unblock"

    #: LA MÊME SONDE, donc la même campagne — l'horloge a bougé, l'identité
    #: non.
    reel = _campagne(tmp_path, desarme=False, probe=avant)["pilot"].run()
    assert reel["verdict"] in (PL.RUN, PL.BLOCK, PL.NOT_RUN)
    assert _events(piece["journal"])[-1] == "block", \
        "le chemin réel n'a pas refermé le désarmement"


# ============================================================================
# LES NEUF FAITS DE §2ter.5 (R7) — addendum 1.7 du contrat de preuve
# ============================================================================

def _identites(sonde, scenario) -> dict:
    """Les `cloid` d'un scénario, par rôle."""
    pas = sonde.plan[R.SCENARIOS.index(scenario)]
    return {i["role"]: i["cloid"] for i in pas["intentions"]}


def _par_nom(rapport) -> dict:
    return {r["scenario"]: r for r in rapport["scenarios"]}


def _pendant(monkeypatch, scenario, effet):
    """`_pendant_la_concurrence`, pour tout scénario nommé."""
    original = PL.PROCEDURES[scenario]

    def _arme(pilot, step):
        effet(True)
        try:
            return original(pilot, step)
        finally:
            effet(False)

    monkeypatch.setattr(PL, "PROCEDURES", {**PL.PROCEDURES, scenario: _arme})


def test_a_resting_order_executed_before_its_cancel_is_an_observation(
        tmp_path):
    """REPOS → EXÉCUTÉ : PUBLIÉ, NON MESURÉ, SOLDÉ — JAMAIS UN ARRÊT (R7).
    Avant cette livraison, la campagne BLOQUAIT ici."""
    sonde = _probe()
    piece = _campagne(tmp_path, probe=sonde, trace={
        **TRACE, "repos-annule": ["fill", "cancel_answered_error"]})
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    vu = _par_nom(rapport)["repos-annule"]
    assert vu["class"] == PL.NOT_MEASURED
    assert vu["facts"] == {"C1-repos": PL.NOT_MEASURED}
    assert vu["observed"]["observation"] == PL.RESTING_THEN_EXECUTED
    assert vu["observed"]["category"] == "executed"
    assert vu["observed"]["cancel"] == "rejected"
    assert vu["observed"]["settled_after_observation"] is True
    # LA CLÔTURE EST CELLE QUE LE PLAN DÉCLARE, et elle est partie.
    assert _identites(sonde, "repos-annule")["close"] in [
        m["cloid"] for m in piece["double"].markets]
    assert piece["double"].position == 0.0


def test_a_natural_partial_fill_on_a_resting_order_is_published_and_settled(
        tmp_path):
    """LE FILL PARTIEL NATUREL — l'autre observation facultative de R7 :
    publié, fait de repos non mesuré, position partielle soldée."""
    sonde = _probe()
    piece = _campagne(tmp_path, probe=sonde, trace={
        **TRACE, "repos-accuse-perdu": ["partial_fill", "nothing"]})
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    vu = _par_nom(rapport)["repos-accuse-perdu"]
    assert vu["observed"]["observation"] == PL.NATURAL_PARTIAL_FILL
    assert vu["observed"]["category"] == "cancelled"
    assert vu["observed"]["fills"] == 1
    assert vu["facts"]["C4-repos"] == PL.NOT_MEASURED
    # RETROUVÉ PAR `cloid` QUAND MÊME : l'accusé jeté a été relu, et
    # l'`oid` rendu est le sien — ces deux faits-là sont établis.
    assert vu["facts"]["C1-repos-sans-accusé"] == PL.ESTABLISHED
    assert vu["facts"]["C3"] == PL.ESTABLISHED
    assert vu["class"] == PL.NOT_MEASURED
    assert _identites(sonde, "repos-accuse-perdu")["close"] in [
        m["cloid"] for m in piece["double"].markets]
    assert piece["double"].position == 0.0


def test_c4_repos_requires_an_accepted_cancel(tmp_path):
    """L'ANNULATION DOIT ÊTRE ACCEPTÉE — `success` fait partie du prédicat
    de *C4-repos* et de *C1-repos* ; sinon NÉGATIF, campagne poursuivie."""
    class AnnulationRefuseeMaisAnnulee(ExchangeDouble):
        def cancel_by_cloid(self, coin, cloid):
            super().cancel_by_cloid(coin, cloid)
            return {"status": "ok", "response": {"type": "cancel", "data": {
                "statuses": [{"error": "Order was never placed, already "
                                       "canceled, or filled"}]}}}

    piece = _campagne(tmp_path, double=AnnulationRefuseeMaisAnnulee(
        **_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    par_nom = _par_nom(rapport)
    assert par_nom["repos-annule"]["observed"]["cancel"] == "rejected"
    assert par_nom["repos-annule"]["observed"]["category"] == "cancelled"
    assert par_nom["repos-annule"]["facts"] == {"C1-repos": PL.NEGATIVE}
    assert par_nom["repos-accuse-perdu"]["facts"]["C4-repos"] == PL.NEGATIVE
    assert par_nom["repos-accuse-perdu"]["facts"]["C1-repos-sans-accusé"] \
        == PL.ESTABLISHED


def test_the_lost_ack_oid_is_compared_to_the_discarded_answer(tmp_path):
    """L'`oid` RENDU PAR `orderStatus(cloid)` EST CELUI DE L'ACCUSÉ JETÉ,
    tenu par le pilote contre l'`answer` du témoin ; sinon NÉGATIF."""
    sonde = _probe()
    perdu = _identites(sonde, "repos-accuse-perdu")["open"]

    class AutreOid(ExchangeDouble):
        def _status(self, body):
            vu = super()._status(body)
            if body.get("oid") == perdu and vu.get("status") == "order":
                vu["order"]["order"]["oid"] += 1_000
            return vu

    piece = _campagne(tmp_path, probe=sonde, double=AutreOid(
        **_scene(script=_trace(sonde))))
    rapport = piece["pilot"].run()

    vu = _par_nom(rapport)["repos-accuse-perdu"]
    assert vu["facts"]["C1-repos-sans-accusé"] == PL.NEGATIVE
    assert vu["facts"]["C3"] == PL.NEGATIVE
    assert vu["observed"]["acked_oid"] is not None
    assert vu["observed"]["oid"] == vu["observed"]["acked_oid"] + 1_000
    assert _par_nom(rapport)["repos-annule"]["class"] == PL.ESTABLISHED


def test_c4_after_fill_requires_the_documented_error(tmp_path):
    """*C4-après-fill* EXIGE L'ERREUR DOCUMENTÉE : une annulation acceptée
    sur un ordre exécuté est négative pendant que *C1-exécutable* et *C2*
    restent établis — trois faits, trois classes."""
    piece = _campagne(tmp_path, trace={**TRACE,
                                       "remplissage-clos": ["nothing", "nothing"]})
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    vu = _par_nom(rapport)["remplissage-clos"]
    assert vu["observed"]["cancel_after_fill"] == "accepted"
    assert vu["facts"] == {"C1-exécutable": PL.ESTABLISHED,
                           "C2": PL.ESTABLISHED,
                           "C4-après-fill": PL.NEGATIVE}
    assert vu["class"] == PL.NEGATIVE
    assert rapport["facts"]["C4-après-fill"] == PL.NEGATIVE
    assert rapport["facts"]["C1-exécutable"] == PL.ESTABLISHED


def test_c2_requires_the_close_oid_in_user_fills_by_time(tmp_path,
                                                          monkeypatch):
    """*C2* SE LIT SUR L'OUVERTURE ET SUR SA CLÔTURE : sans l'`oid` de la
    clôture, NÉGATIF ; *C4-après-fill*, qui n'exige que l'ouverture, reste
    établi."""
    sonde = _probe()
    cloture = _identites(sonde, "remplissage-clos")["close"]

    class IndexSansLaCloture(ExchangeDouble):
        def __call__(self, body):
            if body.get("type") == "userFillsByTime":
                self.bodies.append("userFillsByTime")
                self.calls.append(("userFillsByTime", None))
                return [f for f in self.fills if f.get("cloid") != cloture]
            return super().__call__(body)

    piece = _campagne(tmp_path, probe=sonde, double=IndexSansLaCloture(
        **_scene(script=_trace(sonde))))
    rapport = piece["pilot"].run()

    vu = _par_nom(rapport)["remplissage-clos"]
    assert vu["observed"]["close_oid"] is not None
    assert vu["observed"]["fills_found"] is False
    assert vu["observed"]["fills_reads"] == PL.Pilot.READS_MAX
    assert vu["facts"]["C2"] == PL.NEGATIVE
    assert vu["facts"]["C4-après-fill"] == PL.ESTABLISHED
    assert vu["facts"]["C1-exécutable"] == PL.ESTABLISHED


def test_c2_reads_user_fills_too_and_a_capped_history_is_not_measured(
        tmp_path):
    """LA SECONDE SOURCE, `userFills` ; au plafond, `fills` nul et *C2* NON
    MESURÉ, jamais établi."""
    from openinterests.research.machine.hl_transport import FILLS_CAP

    class HistoriqueAuPlafond(ExchangeDouble):
        def __call__(self, body):
            if body.get("type") == "userFills":
                self.bodies.append("userFills")
                self.calls.append(("userFills", None))
                return [{"coin": "ETH", "oid": 1, "sz": "1.0"}] * FILLS_CAP
            return super().__call__(body)

    piece = _campagne(tmp_path, double=HistoriqueAuPlafond(
        **_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()

    # AU PLAFOND, LE NOYAU REFUSE DÉJÀ DE RÉCONCILIER — « jamais abouti »
    # doit être positivement établi — et la campagne s'arrête AVANT le
    # chemin de remplissage : c'est le noyau gelé qui parle, pas C2.
    assert rapport["verdict"] == PL.BLOCK
    assert "historique d'exécutions" in rapport["why"], rapport["why"]
    assert "remplissage-clos" not in _par_nom(rapport)
    # ET LA LECTURE DE C2, prise seule sur un tel état, ne rend jamais
    # « établi » : elle rend « rien à mesurer ».
    pilote = _campagne(tmp_path / "seul", pause=lambda _s: None)["pilot"]

    class _Port:
        def snapshot(self):
            return {"outcome": "accepted", "open": [], "positions": [],
                    "fills": None}

    pilote.port = _Port()
    assert pilote._user_fills_carry_until((1, 2)) is None
    assert pilote._user_fills_carry_until(()) is False


def test_c2_is_negative_when_user_fills_lacks_an_oid(tmp_path):
    """… ET UN `userFills` LISIBLE QUI NE PORTE PAS LES DEUX `oid`
    contredit *C2* : négatif, pas non mesuré. Deux sources, deux
    lectures, et chacune compte."""
    class UserFillsMuet(ExchangeDouble):
        def __call__(self, body):
            if body.get("type") == "userFills":
                self.bodies.append("userFills")
                self.calls.append(("userFills", None))
                return []
            return super().__call__(body)

    piece = _campagne(tmp_path, double=UserFillsMuet(
        **_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()

    vu = _par_nom(rapport)["remplissage-clos"]
    assert vu["observed"]["in_user_fills"] is False
    assert vu["observed"]["fills_found"] is True
    assert vu["facts"]["C2"] == PL.NEGATIVE


def test_c3_latency_is_reconstructed_from_the_transcript(tmp_path):
    """*C3* EST UNE LATENCE, PAS UN COMPTEUR, recalculée ici depuis le
    transcript relu ; une valeur venue du processus ne tiendrait pas."""
    from openinterests.research.machine import transcript as T
    sonde = _probe()
    perdu = _identites(sonde, "repos-accuse-perdu")["open"]
    piece = _campagne(tmp_path, probe=sonde)
    rapport = piece["pilot"].run()
    assert rapport["verdict"] == PL.RUN, rapport["why"]

    vu = _par_nom(rapport)["repos-accuse-perdu"]["observed"]
    latence = vu["indexing_latency_s"]
    assert latence["reads"] == vu["indexed_after_reads"] == 2
    lignes = T.read(piece["pilot"].directory / "transcript.jsonl")["lines"]
    envoi = next(l for l in lignes if l.get("kind") == "call"
                 and l["verb"] == "place" and l["arguments"]["cloid"] == perdu)
    accuse = next(l for l in lignes if l.get("kind") == "answer"
                  and l["call_seq"] == envoi["seq"])
    questions = [l["seq"] for l in lignes if l.get("kind") == "call"
                 and l["verb"] == "orderStatus"
                 and l["arguments"]["cloid"] == perdu]
    reponses = [l for l in lignes if l.get("kind") == "answer"
                and l["call_seq"] in questions and l["seq"] > accuse["seq"]]
    assert reponses[0]["body"]["status"] == "unknownOid"
    assert reponses[1]["body"]["status"] != "unknownOid"
    # L'ORIGINE EST L'ENVOI (§2ter.5 : « entre l'envoi dont l'accusé a été
    # jeté et la première réponse ») — la ligne `call place`, écrite avant
    # l'appel, jamais l'`answer` de l'accusé : la durée de l'appel signé
    # fait partie de la latence, et un accusé réellement perdu n'a pas de
    # ligne `answer` d'où partir.
    assert latence["lower"] == reponses[0]["t_mono"] - envoi["t_mono"]
    assert latence["upper"] == reponses[1]["t_mono"] - envoi["t_mono"]
    assert accuse["t_mono"] > envoi["t_mono"]
    assert 0 <= latence["lower"] <= latence["upper"]
    # ET ELLE EST ABSENTE LÀ OÙ RIEN NE SE CALCULE.
    assert PL._indexing_latency(lignes, "0xinconnu") is None


def test_an_executed_concurrency_order_is_closed_by_its_declared_close(
        tmp_path):
    """AUCUN CHEMIN NE LAISSE UNE POSITION DERRIÈRE LUI (R7) — la
    concurrence comprise : sa position, ouverte par construction, est
    soldée par la clôture DÉCLARÉE avant le scénario suivant."""
    sonde = _probe()
    piece = _campagne(tmp_path, probe=sonde)
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    vu = _par_nom(rapport)["concurrence"]
    assert vu["observed"]["category"] == "executed"
    assert vu["observed"]["settled"] is True
    assert vu["facts"] == {"C4-concurrence": PL.ESTABLISHED}
    marches = [m["cloid"] for m in piece["double"].markets]
    assert _identites(sonde, "concurrence")["close"] in marches
    # ET LA SONDE DE MISE À PLAT N'A PLUS RIEN À SOLDER : son inventaire
    # ne porte que son propre ordre, et aucune sortie mintée par L2.
    assert marches.index(_identites(sonde, "concurrence")["close"]) \
        < len(marches) and len(marches) == 2


def test_a_port_refusal_before_the_send_is_not_measured_and_continues(
        tmp_path, monkeypatch):
    """LE REFUS DU PORT AVANT L'ENVOI NE MESURE RIEN (R7) : sans prix de
    marque rien ne part, le fait est NON MESURÉ et la campagne continue."""
    class SansPrixPendant(ExchangeDouble):
        muet = False

        def __call__(self, body):
            if self.muet and body.get("type") == "metaAndAssetCtxs":
                self.bodies.append("metaAndAssetCtxs")
                return [{"universe": []}, []]
            return super().__call__(body)

    double = SansPrixPendant(**_scene(script=_trace(_probe())))
    _pendant(monkeypatch, "repos-annule",
             lambda arme: setattr(double, "muet", arme))
    piece = _campagne(tmp_path, double=double)
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    vu = _par_nom(rapport)["repos-annule"]
    assert vu["class"] == PL.NOT_MEASURED
    assert "refus du port" in vu["observed"]["not_measured"]
    assert "prix de marque" in vu["observed"]["not_measured"]
    assert _identites(piece["probe"], "repos-annule")["open"] not in [
        o["cloid"] for o in piece["double"].orders]
    assert _par_nom(rapport)["repos-accuse-perdu"]["class"] == PL.ESTABLISHED


def test_the_authorization_names_the_commit_the_probe_reads(tmp_path):
    """LE NEUVIÈME NOM : le commit. Un autre commit que celui que la sonde
    LIT sur l'arbre vaut `NOT_RUN`, zéro transport (addendum 1.7 §7)."""
    sonde = _probe()
    autre = _autorisation(sonde, commit="0" * 40)
    piece = _campagne(tmp_path, probe=sonde, authorization_document=autre)
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.NOT_RUN
    assert "commit" in rapport["why"]
    assert piece["double"].orders == [] and piece["double"].bodies == []
    assert "commit" in PL.REQUIRED_AUTHORIZATION
    assert len(PL.REQUIRED_AUTHORIZATION) == 9


def test_the_report_publishes_the_nine_facts_flat(tmp_path):
    """LES NEUF FAITS, À PLAT, DANS UNE CLASSE FERMÉE — tous établis sur
    le chemin nominal."""
    rapport = _campagne(tmp_path)["pilot"].run()
    tous = {fait for faits in R.FACTS.values() for fait in faits}
    assert set(rapport["facts"]) == tous and len(tous) == 9
    assert set(rapport["facts"].values()) == {PL.ESTABLISHED}
    for vu in rapport["scenarios"]:
        assert set(vu["facts"]) == set(R.FACTS[vu["scenario"]])
        assert set(vu["facts"].values()) <= set(PL.SCENARIO_CLASSES)


def test_the_classification_refuses_a_fact_outside_the_closed_table(
        tmp_path):
    """UN RAPPORT NE CLASSE QUE L'ENSEMBLE QUE §2ter.5 NOMME : un fait en
    trop, manquant ou hors classe est un refus."""
    piece = _campagne(tmp_path)
    pilote, pas = piece["pilot"], piece["probe"].plan[0]
    for faux in ({"C99": PL.ESTABLISHED},
                 {"C1-repos": PL.ESTABLISHED, "C2": PL.ESTABLISHED},
                 {},
                 {"C1-repos": "pass"}):
        with pytest.raises(PL._Blocked) as leve:
            pilote._classify(pas, faux, {})
        assert "classement" in str(leve.value)
    # LA CLASSE DU SCÉNARIO EST LA PLUS GRAVE DE SES FAITS.
    pas_perdu = piece["probe"].plan[R.SCENARIOS.index("repos-accuse-perdu")]
    melange = pilote._classify(pas_perdu, {
        "C1-repos-sans-accusé": PL.ESTABLISHED, "C3": PL.NOT_MEASURED,
        "C4-repos": PL.NEGATIVE}, {})
    assert melange["class"] == PL.NEGATIVE
    melange = pilote._classify(pas_perdu, {
        "C1-repos-sans-accusé": PL.ESTABLISHED, "C3": PL.NOT_MEASURED,
        "C4-repos": PL.ESTABLISHED}, {})
    assert melange["class"] == PL.NOT_MEASURED


# ============================================================================
# ROUND CORRECTIF — trois constats du gate
# ============================================================================

def test_a_discarded_send_without_its_witness_answer_is_unknown_never_silent(
        tmp_path):
    """L'ACCUSÉ JETÉ SE LIT DANS LES LIGNES DU TÉMOIN, OU C'EST L'INCONNU ;
    un témoin sans l'attribut casse bruyamment."""
    pilote = _campagne(tmp_path, pause=lambda _s: None)["pilot"]

    class _Temoin:
        _lines = [{"kind": "call", "verb": "place", "seq": 3,
                   "arguments": {"cloid": "0xsansreponse"}}]

    pilote.recorder = _Temoin()
    with pytest.raises(PL._Blocked) as leve:
        pilote._refuse_a_discarded_rejection("0xjamaisenvoye")
    assert "aucun `call place`" in str(leve.value)
    with pytest.raises(PL._Blocked) as leve:
        pilote._refuse_a_discarded_rejection("0xsansreponse")
    assert "réponse absente" in str(leve.value)

    class _TemoinSansLignes:
        pass

    pilote.recorder = _TemoinSansLignes()
    with pytest.raises(AttributeError):
        pilote._discarded_answer("0xsansreponse")


def test_the_flat_facts_take_the_gravest_class_never_the_first_seen():
    """LA MÊME HIÉRARCHIE AU RAPPORT QU'AU SCÉNARIO : la classe la plus
    grave l'emporte quel que soit l'ordre ; un fait non porté est non
    mesuré ; une classe hors table est un refus."""
    fait = "C1-repos"
    for ordre in (("established", "negative"), ("negative", "established"),
                  ("established", "not_measured", "established")):
        resultats = [{"facts": {fait: classe}} for classe in ordre]
        attendu = PL.NEGATIVE if "negative" in ordre else PL.NOT_MEASURED
        assert PL._facts_flat(resultats)[fait] == attendu, ordre
    assert PL._facts_flat([{"facts": {fait: PL.ESTABLISHED}}])[fait] \
        == PL.ESTABLISHED
    assert PL._facts_flat([])["C2"] == PL.NOT_MEASURED
    assert set(PL._facts_flat([])) == {
        f for faits in R.FACTS.values() for f in faits}
    with pytest.raises(PL._Blocked):
        PL._facts_flat([{"facts": {fait: "pass"}}])
    assert PL._gravest([]) == PL.ESTABLISHED


def test_a_declared_close_that_leaves_the_position_stops_the_campaign(
        tmp_path):
    """LA FRONTIÈRE « CLÔTURE PUIS POSITION RELUE NULLE » ARRÊTE, elle ne
    note pas : une clôture déclarée acquittée qui ne réduit rien, sur la
    concurrence, est un `BLOCK` nommé — jamais un fait établi avec une
    position derrière lui."""
    class SortieSansEffetSurLaConcurrence(ExchangeDouble):
        def market_open(self, coin, buys, qty, px, slippage, cloid=None,
                        reduce_only=False):
            reponse = super().market_open(coin, buys, qty, px, slippage,
                                          cloid=cloid, reduce_only=reduce_only)
            if len(self.markets) == 2:          # la clôture de la concurrence
                self.position -= qty * (1 if buys else -1)
            return reponse

    piece = _campagne(tmp_path, double=SortieSansEffetSurLaConcurrence(
        **_scene(script=_trace(_probe()))))
    rapport = piece["pilot"].run()

    assert rapport["verdict"] == PL.BLOCK
    assert "non nulle" in rapport["why"], rapport["why"]
    par_nom = _par_nom(rapport)
    assert "remplissage-clos" in par_nom and "concurrence" not in par_nom


# ============================================================================
# LE REDÉMARRAGE AVEC POSITION OUVERTE, PROVOQUÉ — addendum 1.8 §3
# ============================================================================

def _mort_simulee(tmp_path):
    """La mort du processus, en test : le harnais de pannes est armé à
    budget NUL avant de lever, de sorte que le `finally` du pilote — qui
    n'existe pas pour un `os._exit` — ne puisse plus rien écrire ni mettre
    à plat. L'état laissé est celui d'une panne : journal, transcript et
    exchange tels que la mort les a trouvés."""
    from crash_harness import SimulatedCrash, crash_after
    harnais = crash_after(0, tmp_path)
    codes = []

    def die(code):
        codes.append(code)
        harnais.__enter__()
        raise SimulatedCrash(f"le processus meurt avec le code {code}")

    def fermer():
        """Rend les primitives d'écriture au processus de test — seulement
        si la mort a eu lieu. Un test qui n'attend AUCUNE mort l'appelle
        aussi : sous une mutation qui fait mourir là où rien ne devait
        mourir, le harnais resterait armé pour tous les tests suivants."""
        if codes:
            harnais.__exit__(None, None, None)
    return die, codes, fermer


def _campagne_de_redemarrage(tmp_path, **kw):
    sonde = _probe(candidate=f"{CAND}@redemarrage")
    return _campagne(tmp_path, probe=sonde, **kw)


def test_a_provoked_restart_leaves_a_position_open_and_recovery_proves_it_flat(
        tmp_path):
    """LA MESURE QUE §2quater.2.3 (b) EXIGE, PROVOQUÉE : l'ordre traversant
    s'exécute, la position est relue non nulle, la déclaration est écrite,
    et le processus meurt sur une ligne `call` sans réponse — sans mise à
    plat ni réarmement. La voie d'incident reprend cette tentative rompue
    et le lecteur de §6.4 prouve la position nulle : c'est la mesure."""
    from crash_harness import SimulatedCrash
    from openinterests.research.machine import flat_proven as FP
    from openinterests.research.machine import recovery as REC
    from openinterests.research.machine import transcript as T
    from openinterests.research.machine.wiring import Wiring
    die, codes, fermer = _mort_simulee(tmp_path)
    piece = _campagne_de_redemarrage(tmp_path, die=die)
    try:
        with pytest.raises(SimulatedCrash):
            piece["pilot"].run(restart=True)
    finally:
        fermer()
    directory = piece["pilot"].directory

    assert codes == [PL.RESTART_EXIT_CODE]
    assert abs(piece["double"].position) > 0, "aucune position laissée ouverte"
    assert "block" not in _events(piece["journal"]), \
        "le coupe-circuit a été armé — la mort a repassé par la mise à plat"
    lignes = T.read(directory / "transcript.jsonl")["lines"]
    assert lignes[-1]["kind"] == "call" \
        and lignes[-1]["verb"] == "clearinghouseState"
    assert REC.broken_measures(directory)["broken"]
    declaration = json.loads(
        (directory / PL.RESTART_DECLARATION).read_text(encoding="utf-8"))
    assert declaration["provoked"] is True
    assert declaration["position"] == pytest.approx(piece["double"].position)
    assert declaration["cloid"] == _identites(
        piece["probe"], "remplissage-clos")["open"]
    assert declaration["oid"] == piece["double"].fills[-1]["oid"]
    for champ in ("commit", "run", "network", "account", "attempt", "date"):
        assert declaration[champ], champ

    # LA REPRISE, ET LA PREUVE — inchangées, et c'est le point.
    REC.recover(directory=directory, journal_path=piece["journal"],
                transport=Wiring(network=piece["probe"].network,
                                 account_address=piece["probe"].account,
                                 signer=piece["double"],
                                 http=piece["double"]).transport,
                plan=piece["probe"].plan, candidate=piece["probe"].label)
    verdict = FP.verdict(directory=directory, journal_path=piece["journal"],
                         plan=piece["probe"].plan, probes_left=0)
    assert verdict["state"] == FP.FLAT_PROVEN, verdict.get("why")
    assert abs(piece["double"].position) <= 1e-12


def test_a_restart_without_an_open_position_does_not_die(tmp_path):
    """SANS POSITION, RIEN N'EST PROVOQUÉ : l'ordre traversant ne trouve
    personne, le pilote ne meurt pas, la mise à plat finale a lieu et le
    verdict est `BLOCK` avec son motif — jamais une mort pour rien."""
    sonde = _probe(candidate=f"{CAND}@redemarrage")
    traversant = _identites(sonde, "remplissage-clos")["open"]
    die, codes, fermer = _mort_simulee(tmp_path)
    piece = _campagne(tmp_path, probe=sonde, die=die, double=ExchangeDouble(
        **_scene(script=_trace(sonde), unmatched={traversant})))

    try:
        rapport = piece["pilot"].run(restart=True)
    finally:
        fermer()

    assert codes == []
    assert rapport["verdict"] == PL.BLOCK
    assert "redémarrage non provoqué" in rapport["why"]
    assert "block" in _events(piece["journal"])
    assert not (piece["pilot"].directory / PL.RESTART_DECLARATION).exists()


class _PositionJamaisRelue(ExchangeDouble):
    """L'ordre s'exécute, mais l'état du compte ne montre aucune position :
    un index en retard, ou un compte qui n'est pas celui qu'on croit."""

    def __call__(self, body):
        if body.get("type") == "clearinghouseState":
            return {"assetPositions": [], "withdrawable": "999.0"}
        return super().__call__(body)


def test_a_restart_whose_position_reads_null_does_not_die(tmp_path):
    """LA POSITION SE RELIT, ELLE NE SE DÉDUIT PAS DU FILL : exécuté mais
    relu nul, il n'y a rien à laisser ouvert — mourir là mesurerait un
    redémarrage sans position, et la déclaration mentirait."""
    sonde = _probe(candidate=f"{CAND}@redemarrage")
    die, codes, fermer = _mort_simulee(tmp_path)
    piece = _campagne(tmp_path, probe=sonde, die=die,
                      double=_PositionJamaisRelue(**_scene(script=_trace(sonde))))

    try:
        rapport = piece["pilot"].run(restart=True)
    finally:
        fermer()

    assert codes == []
    assert rapport["verdict"] == PL.BLOCK
    assert "position relue nulle" in rapport["why"]
    assert not (piece["pilot"].directory / PL.RESTART_DECLARATION).exists()


class _ExecuteMaisReluAnnule(ExchangeDouble):
    """L'accusé dit `filled`, la relecture dit `canceled` : deux faits de
    l'exchange qui se contredisent, et c'est la RELECTURE qui décide."""

    def _status(self, body):
        lu = super()._status(body)
        if lu.get("status") == "order" and lu["order"]["status"] == "filled":
            return {"status": "order", "order": {**lu["order"],
                                                 "status": "canceled"}}
        return lu


def test_a_restart_whose_order_did_not_execute_does_not_die(tmp_path):
    """LE STATUT TERMINAL RELU DÉCIDE, PAS L'ACCUSÉ : relu annulé, l'ordre
    n'a rien ouvert pour l'exchange, et le pilote ne meurt pas dessus."""
    sonde = _probe(candidate=f"{CAND}@redemarrage")
    die, codes, fermer = _mort_simulee(tmp_path)
    piece = _campagne(tmp_path, probe=sonde, die=die,
                      double=_ExecuteMaisReluAnnule(**_scene(script=_trace(sonde))))

    try:
        rapport = piece["pilot"].run(restart=True)
    finally:
        fermer()

    assert codes == []
    assert rapport["verdict"] == PL.BLOCK
    assert "l'ordre traversant est 'cancelled'" in rapport["why"]
    assert not (piece["pilot"].directory / PL.RESTART_DECLARATION).exists()


def test_the_nominal_campaign_never_calls_die(tmp_path):
    """LA MORT N'A QU'UN CHEMIN : le redémarrage provoqué. Une campagne
    ordinaire ne l'appelle jamais, ni sur son chemin nominal ni à sa mise
    à plat finale."""
    die, codes, fermer = _mort_simulee(tmp_path)
    piece = _campagne(tmp_path, die=die)

    try:
        rapport = piece["pilot"].run()
    finally:
        fermer()

    assert rapport["verdict"] == PL.RUN, rapport["why"]
    assert codes == []
    assert not (piece["pilot"].directory / PL.RESTART_DECLARATION).exists()


# ============================================================================
# RÉVISION R9 — LES FILLS HISTORIQUES SONT PUBLIÉS DANS LE RAPPORT
# ============================================================================

def test_a_historical_fill_is_published_in_the_campaign_report(tmp_path):
    """R9 — un fill d'`oid` inconnu antérieur à la fenêtre ne bloque pas,
    mais il n'est jamais ignoré : le rapport de campagne le publie. Celui-ci
    est le premier fill ETH du compte d'essai, le 2026-09-12."""
    double = ExchangeDouble(script=_trace(_probe()), **SCENE_DE_COMPTE)
    double.fills = [{"coin": "ETH", "px": "2503.5", "sz": "0.004",
                     "oid": 59934052731, "tid": 1, "time": 1789197718524,
                     "hash": "0x1"}]
    rapport = _campagne(tmp_path, double=double)["pilot"].run()
    assert rapport["verdict"] == PL.RUN, rapport["why"]
    assert rapport["historical_fills"] == [59934052731]


def test_a_campaign_without_history_publishes_none(tmp_path):
    """Et une campagne sur un compte sans passé n'en invente aucun."""
    rapport = _campagne(tmp_path)["pilot"].run()
    assert rapport["verdict"] == PL.RUN, rapport["why"]
    assert rapport["historical_fills"] == []


def test_a_standard_account_that_never_chose_its_mode_reads_default(tmp_path):
    """Gate de capital, 2026-09-21 : un compte Standard qui n'a jamais
    choisi de mode rend `default` (documentation officielle de
    `userAbstraction`) ; la campagne l'admet comme `disabled`, et publie la
    valeur lue telle quelle."""
    rapport = _campagne(tmp_path, double=ExchangeDouble(
        **_scene(script=_trace(_probe()), modes=("default",))))["pilot"].run()
    assert rapport["verdict"] == PL.RUN, rapport["why"]
    assert {m["value"] for m in rapport["account_checks"]["modes"]} \
        == {"default"}
