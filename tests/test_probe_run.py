"""LE PILOTE DE SONDE — la séquence, les arrêts, la mise à plat, la
publication. Sur DOUBLURES, et rien d'autre.

`MACHINE-V2.md` §2ter.5 ; contrat L3 §6.1, §6.2, §6.5 ; plan d'exécution
externe §4.

CE QUE CE LOT PROUVE, ET CE QU'IL NE PROUVE PAS
------------------------------------------------
Il prouve l'ORCHESTRATION : dans quel ordre les contrôles tombent, ce qui
arrête tout, ce qui déclenche la mise à plat, ce qui est publié. Il ne
prouve AUCUN résultat de classe C — ceux-là exigent l'exchange, et le
mécanisme de chaque scénario est un seam injecté que le lot suivant
écrira.

AUCUN CONTACT RÉEL
-------------------
Toutes les clés sont FACTICES et écrites en clair ici. Aucun test ne lit
`.env`, aucun n'atteint le réseau, aucun ne signe. Le transport est une
doublure qui COMPTE ses appels : « le transport a-t-il été touché ? » est
la seule façon de répondre à « le mode sec est-il vraiment sec ? ».
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import probe_run as PR      # noqa: E402
from openinterests.research.machine import identity_check as I  # noqa: E402
from openinterests.research.machine.execution import \
    ExecutionRefusal                                            # noqa: E402

FAUSSE_CLE = "1" * 64
AGENT = "0x00000000000000000000000000000000000000a1"
COMPTE = "0x00000000000000000000000000000000000000c2"
CAND = "M1-C1-V2"


def _env(**kw):
    base = {"HL_AGENT_KEY": FAUSSE_CLE, "HL_ACCOUNT_ADDRESS": COMPTE}
    base.update(kw)
    return {k: v for k, v in base.items() if v is not None}


def _derive(_secret):
    return AGENT


class Transport:
    """Une doublure qui COMPTE. Ce qu'elle enregistre est l'oracle du mode
    sec : un transport touché est un transport touché, quelle que soit
    l'intention affichée."""

    def __init__(self, position=0.0, orders=()):
        self.appels = []
        self.position = position
        self.orders = list(orders)

    def __call__(self, verb, **arguments):
        self.appels.append(verb)
        if verb == "clearinghouseState":
            return {"status": "ok", "withdrawable": "999.0",
                    "position": self.position}
        if verb == "openOrders":
            return {"status": "ok", "orders": list(self.orders)}
        return {"status": "ok"}


def _pins(ok=True):
    return (lambda *_a, **_k: {"ok": ok, "why": [] if ok else ["non épinglé"],
                               "pins": {}})


#: Un commit PLAUSIBLE pour les tests. Pas le placeholder zéro : le pilote
#: refuse celui-là avant d'écrire, précisément pour qu'un rapport ne puisse
#: pas nommer un commit qui n'a pas existé.
COMMIT = "a" * 40


def _sonde(network="testnet"):
    """La sonde INJECTÉE. En production `run()` en construit une vraie, qui
    LIT HEAD et refuse si l'arbre s'en écarte ; ici on injecte, sinon
    chaque test exigerait un arbre de travail propre. Ce que le chemin par
    défaut fait est tenu par ses propres tests, juste en dessous."""
    return PR._bare_probe(CAND, network, COMMIT, commit=COMMIT)


def _run(tmp_path, **kw):
    #: UN MÉCANISME DE SCÉNARIO PAR DÉFAUT. Le pilote REFUSE désormais de
    #: tourner sans : une campagne qui n'exerce rien rendrait un vert
    #: indiscernable d'une campagne complète. Les tests qui veulent une
    #: séquence particulière passent le leur.
    kw.setdefault("scenario", lambda nom, **_k: {"ok": True})
    kw.setdefault("probe", _sonde(kw.get("network", "testnet")))
    kw.setdefault("network", "testnet")
    kw.setdefault("candidate", CAND)
    kw.setdefault("env", _env())
    kw.setdefault("derive", _derive)
    kw.setdefault("dependencies", _pins())
    kw.setdefault("directory", tmp_path / "tentative")
    kw.setdefault("out", lambda *_a: None)
    return PR.run(**kw)


# ============================================================================
# LE MODE SEC NE TOUCHE AUCUN TRANSPORT
# ============================================================================

def test_a_dry_run_never_touches_the_transport(tmp_path):
    """« Dry-run ou équivalent ne peut appeler aucun transport. »

    L'oracle n'est pas ce que le mode sec DIT de lui-même : c'est le
    compteur de la doublure. Un mode sec qui appelle une lecture « juste
    pour vérifier » n'est pas sec, et c'est exactement ainsi qu'un premier
    contact non voulu arrive.
    """
    transport = Transport()
    report = _run(tmp_path, transport=transport, dry_run=True)
    assert transport.appels == []
    assert report["dry_run"] is True
    assert report["scenarios"], "le plan doit être rendu même à sec"


def test_a_dry_run_still_reports_what_it_would_do(tmp_path):
    """Un mode sec muet ne sert à rien : il doit publier le plan et l'état
    des préconditions, sinon on le lance pour ne rien apprendre."""
    report = _run(tmp_path, transport=Transport(), dry_run=True)
    assert [s["scenario"] for s in report["scenarios"]][:3] == \
        ["C1a", "C1b", "C1c"]
    assert report["identity"]["local"] == I.LOCAL_PASS
    assert report["identity"]["testnet_authorization"] == I.TESTNET_NOT_RUN


# ============================================================================
# LES REFUS TOMBENT AVANT TOUT CONTACT
# ============================================================================

@pytest.mark.parametrize("reseau", ["mainnet", "MAINNET", "Mainnet"])
def test_mainnet_is_refused_before_any_signer_exists(tmp_path, reseau):
    """« Mainnet refusé AVANT construction d'un signataire. » Le refus
    porte sur le mot, avant qu'un objet capable de signer ait été
    construit : un signataire qui existe est un signataire qui peut
    partir."""
    transport = Transport()
    with pytest.raises(ExecutionRefusal) as leve:
        _run(tmp_path, network=reseau, transport=transport)
    # LE REFUS NOMME LE RÉSEAU. « Une exception a été levée » laisserait
    # n'importe quel autre refus tenir sa place, et le test passerait pour
    # une raison qui n'est pas la sienne.
    assert "refusé" in str(leve.value) and reseau.lower() in str(leve.value)
    assert transport.appels == []


@pytest.mark.parametrize("absent", [None, "", "   "])
def test_a_network_that_is_not_declared_is_refused(tmp_path, absent):
    """Aucune bascule implicite : une valeur absente ne choisit rien.

    ET LE REFUS DOIT NOMMER L'ABSENCE. La campagne l'a montré : se
    contenter d'exiger « une exception » laissait le refus du réseau
    INCONNU prendre la place de celui du réseau ABSENT — deux causes, un
    seul constat, et le test passait sans rien distinguer.
    """
    with pytest.raises(ExecutionRefusal) as leve:
        _run(tmp_path, network=absent, transport=Transport())
    assert "aucun réseau déclaré" in str(leve.value)


@pytest.mark.parametrize("manquante", ["HL_AGENT_KEY", "HL_ACCOUNT_ADDRESS"])
def test_a_missing_variable_blocks_before_any_call(tmp_path, manquante):
    """Variable absente → BLOCK, et le transport n'est pas touché."""
    transport = Transport()
    report = _run(tmp_path, transport=transport,
                  env=_env(**{manquante: None}))
    assert report["verdict"] == PR.BLOCK
    assert transport.appels == []


def test_an_agent_identical_to_the_account_blocks_before_any_call(tmp_path):
    """Agent et compte confondus → BLOCK. La séparation des identités n'est
    pas une préférence de configuration."""
    transport = Transport()
    report = _run(tmp_path, transport=transport, env=_env(
        HL_ACCOUNT_ADDRESS=AGENT))
    assert report["verdict"] == PR.BLOCK
    assert transport.appels == []


def test_dependencies_that_are_not_pinned_block_before_any_call(tmp_path):
    """Aucune version « latest » au moment de la sonde : si les épingles ne
    sont pas résolues, rien ne part."""
    transport = Transport()
    report = _run(tmp_path, transport=transport, dependencies=_pins(ok=False))
    assert report["verdict"] == PR.BLOCK
    assert transport.appels == []


def test_no_local_result_can_ever_declare_the_testnet_authorization(tmp_path):
    """LA PROPRIÉTÉ CENTRALE, portée jusqu'au rapport publié. Aucun chemin
    — vert, bloqué, sec — ne fait dire au pilote que l'agent est
    autorisé."""
    for scene in ({"dry_run": True}, {}, {"env": _env(HL_AGENT_KEY="nope")}):
        report = _run(tmp_path / str(id(scene)), transport=Transport(), **scene)
        assert report["identity"]["testnet_authorization"] == I.TESTNET_NOT_RUN
        assert "autoris" not in report["verdict"].lower()


# ============================================================================
# LA SÉQUENCE, ET SON ORDRE
# ============================================================================

def test_the_sequence_reads_before_and_after_the_scenarios(tmp_path):
    """§4.3 — lecture d'ouverture, les dix scénarios, lecture de clôture.
    Les bornes sont ce qui rend un scénario probant, et elles ENCADRENT :
    une lecture de clôture faite avant la fin ne borne rien."""
    transport = Transport()
    joues = []
    report = _run(tmp_path, transport=transport,
                  scenario=lambda nom, **_k: joues.append(nom) or {"ok": True})
    assert report["verdict"] == PR.RUN
    assert joues == list(PR.SCENARIOS)
    assert transport.appels[0] == "clearinghouseState"
    assert "openOrders" in transport.appels[-2:]


def test_every_scenario_is_attempted_in_the_planned_order(tmp_path):
    """L'ordre du plan est celui de `Probe.plan()` — il n'est pas rejoué à
    la main ici, il est COMPARÉ à lui."""
    joues = []
    _run(tmp_path, transport=Transport(),
         scenario=lambda nom, **_k: joues.append(nom) or {"ok": True})
    assert joues == [step["scenario"] for step in PR.plan_of(CAND, "testnet")]


# ============================================================================
# LES ARRÊTS, ET LA MISE À PLAT
# ============================================================================

def test_a_scenario_that_raises_arms_the_campaign_and_stops_the_rest(
        tmp_path):
    """§6.1 — toute rupture fait passer en `ARMED`, et la campagne cesse
    d'émettre. Continuer après une rupture ajouterait des scénarios non
    probants à une tentative déjà non probante."""
    joues = []

    def scenario(nom, **_k):
        joues.append(nom)
        if nom == "C1c":
            raise RuntimeError("le transport a rendu l'illisible")
        return {"ok": True}

    report = _run(tmp_path, transport=Transport(), scenario=scenario)
    assert report["state"] == PR.ARMED
    assert joues == ["C1a", "C1b", "C1c"], joues
    assert report["verdict"] == PR.BLOCK


def test_being_armed_runs_the_flat_and_says_it(tmp_path):
    """§6.2 — `ARMED` déclenche la mise à plat : inventaire, annulations,
    relecture. Elle passe MÊME quand le témoin ne peut plus écrire, parce
    que la bloquer transformerait une panne de témoin en exposition
    maintenue."""
    transport = Transport(position=3.0, orders=[{"oid": 7}])

    def scenario(nom, **_k):
        raise RuntimeError("rupture") if nom == "C1a" else {"ok": True}

    report = _run(tmp_path, transport=transport, scenario=scenario)
    assert report["state"] == PR.ARMED
    assert report["flat"]["ran"] is True
    assert "cancel" in transport.appels
    assert transport.appels.count("clearinghouseState") >= 2


def test_a_flat_that_leaves_a_position_is_not_flat_proven(tmp_path):
    """Une position non nulle après sortie laisse la tentative en `ARMED` —
    et surtout pas en « mise à plat prouvée ». Déclarer plat ce qu'on n'a
    pas relu nul est la faute que §6.4 nomme."""
    transport = Transport(position=5.0)
    transport_reste = transport

    def scenario(nom, **_k):
        raise RuntimeError("rupture")

    report = _run(tmp_path, transport=transport_reste, scenario=scenario)
    assert report["flat"]["proven"] is False
    assert report["verdict"] == PR.BLOCK


def test_a_broken_attempt_proves_no_scenario_even_the_earlier_ones(tmp_path):
    """§6.5 — « aucun scénario de la tentative rompue ne vaut `pass`, y
    compris ceux dont toutes les lignes précèdent la rupture ». Un scénario
    se prouve aussi par ses bornes, et celles-ci sont postérieures."""
    def scenario(nom, **_k):
        if nom == "C1d":
            raise RuntimeError("rupture")
        return {"ok": True}

    report = _run(tmp_path, transport=Transport(), scenario=scenario)
    assert all(s["status"] != "pass" for s in report["scenarios"])


# ============================================================================
# LA PUBLICATION
# ============================================================================

def test_the_run_publishes_a_report_read_from_the_attempt_directory(
        tmp_path):
    """Le rapport est LU du répertoire de tentative, pas construit de
    mémoire : c'est ce que la tranche précédente a établi, et le pilote ne
    le contourne pas."""
    report = _run(tmp_path, transport=Transport(),
                  scenario=lambda nom, **_k: {"ok": True})
    assert report["published"]["attempt"]["status"]
    assert report["published"]["network"] == "testnet"
    assert report["published"]["passed"] is False


def test_nothing_published_carries_a_secret(tmp_path):
    """La surface publiée est celle qui voyage. Une clé qui y figure est
    une clé perdue."""
    report = _run(tmp_path, transport=Transport(),
                  scenario=lambda nom, **_k: {"ok": True})
    assert FAUSSE_CLE not in str(report)
    assert FAUSSE_CLE not in "\n".join(PR.report_lines(report))


def test_no_secret_reaches_the_transcript(tmp_path):
    """Ni le transcript : il est copié, committé et relu par des tiers."""
    directory = tmp_path / "tentative"
    _run(tmp_path, transport=Transport(), directory=directory,
         scenario=lambda nom, **_k: {"ok": True})
    fichiers = list(directory.glob("*.jsonl"))
    # SANS CETTE LIGNE, LE TEST PASSAIT EN NE VÉRIFIANT RIEN. Un pilote qui
    # n'écrit aucun transcript rendrait le glob vide, la boucle ne
    # tournerait pas, et « aucun secret dans le transcript » serait vrai
    # par ABSENCE de transcript — le motif vert-par-absence exactement.
    assert fichiers, "aucun transcript écrit : il n'y a rien à vérifier"
    for fichier in fichiers:
        assert FAUSSE_CLE not in fichier.read_text(encoding="utf-8")


def test_what_is_printed_never_carries_a_secret(tmp_path):
    """Et la sortie, la surface qu'on oublie parce qu'elle défile."""
    dit = []
    _run(tmp_path, transport=Transport(), out=dit.append,
         scenario=lambda nom, **_k: {"ok": True})
    # `all()` sur une liste VIDE vaut True : sans cette ligne, un pilote
    # devenu muet ferait passer le test sans qu'aucune sortie soit jugée.
    assert dit, "le pilote n'a rien dit : il n'y a rien à vérifier"
    assert all(FAUSSE_CLE not in str(ligne) for ligne in dit)


def test_the_campaign_announces_what_it_runs_on(tmp_path):
    """UNE CAMPAGNE QUI PARLE SANS SE NOMMER N'APPREND RIEN.

    « Il y a eu de la sortie » ne discrimine pas : la campagne l'a montré,
    supprimer la ligne d'en-tête laissait le test vert parce que d'autres
    lignes suivaient. Ce qui compte est qu'elle dise SUR QUOI elle tourne —
    le run, le réseau, le commit — et que l'autorisation d'essai soit
    rappelée comme NON FAITE là où un opérateur la lira.
    """
    dit = []
    _run(tmp_path, transport=Transport(), out=dit.append,
         scenario=lambda nom, **_k: {"ok": True})
    sortie = "\n".join(str(ligne) for ligne in dit)
    assert COMMIT in sortie, "la campagne ne dit pas sur quel commit"
    assert "testnet" in sortie
    assert I.TESTNET_NOT_RUN in sortie
    assert COMPTE in sortie and AGENT in sortie


# ============================================================================
# LE CHEMIN PAR DÉFAUT NE DÉGRADE RIEN
# ============================================================================

def test_without_an_injected_probe_the_real_one_is_built_and_reads_head(
        tmp_path, monkeypatch):
    """LE CONSTAT DU GATE, ET IL ÉTAIT GRAVE. Le repli sans `probe=`
    construisait une sonde qui SAUTE la lecture de HEAD : le chemin le plus
    simple à appeler était le seul qui ne garantissait rien.

    Ici, `_head` refuse — comme sur un arbre qui s'écarte de sa tête — et le
    pilote doit refuser AVEC lui, pas contourner.
    """
    from openinterests.research.machine import probe as R

    def refuse(*_a, **_k):
        raise ExecutionRefusal("l'arbre s'écarte de sa tête")

    monkeypatch.setattr(R, "_head", refuse)
    with pytest.raises(ExecutionRefusal) as leve:
        PR.run(network="testnet", candidate=CAND, env=_env(), derive=_derive,
               dependencies=_pins(), directory=tmp_path / "t",
               transport=Transport(), scenario=lambda n, **_k: {"ok": True},
               out=lambda *_a: None)
    # LE REFUS DOIT ÊTRE CELUI DE L'ARBRE, pas un autre. La campagne l'a
    # montré : se contenter d'exiger « une exception » laissait le refus du
    # commit fictif prendre la place de celui de HEAD — deux causes, un
    # seul constat, et le contournement passait inaperçu.
    assert "s'écarte de sa tête" in str(leve.value), leve.value


def test_a_placeholder_commit_never_reaches_a_transcript(tmp_path):
    """§4.3 — un rapport qui nomme `0000…0` nomme un commit qui n'a pas
    existé. Le placeholder sert au PLAN, où rien n'est publié ; l'écrire
    dans une tentative ferait circuler un vert traçable à rien."""
    transport = Transport()
    with pytest.raises(ExecutionRefusal) as leve:
        PR.run(network="testnet", candidate=CAND, env=_env(), derive=_derive,
               dependencies=_pins(), directory=tmp_path / "t",
               transport=transport, scenario=lambda n, **_k: {"ok": True},
               probe=PR._bare_probe(CAND, "testnet", COMPTE),
               out=lambda *_a: None)
    assert "commit non exploitable" in str(leve.value)
    assert transport.appels == [], "le transport a été touché malgré le refus"


def test_the_report_names_the_scenario_it_armed_on(tmp_path):
    """§4 — un opérateur qui lit l'artefact publié doit savoir SUR QUOI la
    campagne s'est armée. Le message partait sur la sortie, qui défile :
    une sortie n'est pas une trace."""
    def scenario(nom, **_k):
        if nom == "C1c":
            raise RuntimeError("rupture")
        return {"ok": True}

    report = _run(tmp_path, transport=Transport(), scenario=scenario)
    assert report["armed_on"] == "C1c"
    assert report["attempted"] == ["C1a", "C1b", "C1c"]
    lignes = "\n".join(PR.report_lines(report))
    assert "C1c" in lignes and "armé sur" in lignes


def test_the_published_attempt_block_carries_the_values_it_claims(tmp_path):
    """LA VALEUR, PAS SA PRÉSENCE. Vérifier qu'un champ existe laisse passer
    un champ qui contient n'importe quoi — et une doublure de test qui
    accepte tout kwarg sans regarder son type rendrait invisible en CI un
    bug qui casse en production.

    Le mot `attempt` porte deux sens dans ce fichier : l'IDENTIFIANT de la
    tentative pour l'enregistreur, le CHEMIN du répertoire pour le lecteur.
    Ce test les tient tous les deux, séparément.
    """
    directory = tmp_path / "tentative"
    report = _run(tmp_path, transport=Transport(), directory=directory,
                  scenario=lambda nom, **_k: {"ok": True})
    # Le CHEMIN a bien été relu : le bloc porte les mesures d'un transcript
    # réellement écrit, pas un dictionnaire vide.
    bloc = report["published"]["attempt"]
    assert bloc["status"] == "valide", bloc
    assert len(bloc["transcripts"]) == 1
    seul = bloc["transcripts"][0]
    assert seul["name"] == "transcript.jsonl"
    assert seul["lines"] > 0 and seul["bytes"] > 0
    assert seul["chain"] is True
    # Et l'IDENTIFIANT est publié séparément, sans se confondre avec lui.
    assert report["attempt_id"] == PR.ATTEMPT_ID
    assert report["attempt_directory"] == str(directory)


def test_a_departed_tree_never_hides_the_actionable_refusals(tmp_path,
                                                             monkeypatch):
    """LE CONSTAT DU GATE. Quand l'arbre s'écarte de HEAD **et** qu'une
    précondition échoue, l'opérateur doit lire la précondition — la
    variable absente, la dépendance non épinglée — et pas une exception de
    construction qui ne nomme que le premier problème rencontré.

    Les refus se rendent donc AVANT que la vraie sonde soit construite.
    """
    from openinterests.research.machine import probe as R

    def refuse(*_a, **_k):
        raise ExecutionRefusal("l'arbre s'écarte de sa tête")

    monkeypatch.setattr(R, "_head", refuse)
    report = PR.run(network="testnet", candidate=CAND,
                    env=_env(HL_AGENT_KEY=None), derive=_derive,
                    dependencies=_pins(ok=False),
                    directory=tmp_path / "t", transport=Transport(),
                    out=lambda *_a: None)
    assert report["verdict"] == PR.BLOCK
    assert any("HL_AGENT_KEY" in raison for raison in report["why"])
    assert any("épingl" in raison for raison in report["why"])


def test_a_campaign_with_no_scenario_mechanism_is_refused(tmp_path):
    """UNE CAMPAGNE QUI N'EXERCE RIEN NE REND PAS `RUN`.

    Sans mécanisme injecté, la boucle ne touchait aucun transport, ne
    pouvait jamais lever, et la campagne finissait sur `RUN` avec dix noms
    « tentés » — indiscernable d'une campagne où les dix scénarios ont
    réellement tourné. Vert parce que rien n'a été mesuré : le motif des
    sept défauts du 13 août.
    """
    transport = Transport()
    with pytest.raises(ExecutionRefusal) as leve:
        PR.run(network="testnet", candidate=CAND, env=_env(), derive=_derive,
               dependencies=_pins(), directory=tmp_path / "t",
               transport=transport, probe=_sonde(), out=lambda *_a: None)
    assert "n'exerce rien" in str(leve.value)
    assert transport.appels == []


@pytest.mark.parametrize("compte", [
    "0x0", "0x" + "0" * 40, "pas-une-adresse", "0x" + "a" * 39, "0x" + "z" * 40,
])
def test_an_account_without_a_usable_form_is_a_readable_block(tmp_path,
                                                              compte):
    """§3.3 — « la variable est remplie » n'est pas « la variable est
    exploitable ».

    Le contrôle portait sur la CLÉ seulement : le compte pouvait valoir un
    mot, une adresse tronquée ou un zéro, et rien ne l'arrêtait avant qu'un
    transcript le publie. C'est un BLOCK LISIBLE — pas une exception —
    parce que c'est une précondition, et qu'un opérateur doit lire ce qu'il
    doit corriger.
    """
    transport = Transport()
    report = _run(tmp_path, transport=transport,
                  env=_env(HL_ACCOUNT_ADDRESS=compte))
    assert report["verdict"] == PR.BLOCK
    assert any("HL_ACCOUNT_ADDRESS" in raison for raison in report["why"])
    assert transport.appels == []


def test_a_placeholder_account_is_refused_even_if_identity_let_it_pass(
        tmp_path, monkeypatch):
    """LA SECONDE LIGNE DE DÉFENSE, et elle doit exister.

    Le contrôle d'identité attrape une adresse malformée en amont. Si un
    jour il laisse passer un placeholder — parce qu'il a changé, parce
    qu'on l'a contourné —, le pilote refuse quand même avant d'ouvrir le
    transcript. Le refus posé sur le commit avait ce symétrique manquant.
    """
    def identite_trop_permissive(**_kw):
        return {"local": I.LOCAL_PASS, "why": [], "agent_address": AGENT,
                "account_address": "0x0", "distinct": True,
                "testnet_authorization": I.TESTNET_NOT_RUN}

    monkeypatch.setattr(I, "check", identite_trop_permissive)
    transport = Transport()
    with pytest.raises(ExecutionRefusal) as leve:
        PR.run(network="testnet", candidate=CAND, env=_env(), derive=_derive,
               dependencies=_pins(), directory=tmp_path / "t",
               transport=transport, scenario=lambda n, **_k: {"ok": True},
               probe=_sonde(), out=lambda *_a: None)
    assert "compte non exploitable" in str(leve.value)
    assert transport.appels == []


def test_the_account_is_checked_before_the_real_probe_is_built(tmp_path,
                                                               monkeypatch):
    """§7 — TOUTES les préconditions AVANT la vraie sonde. Ici l'arbre
    s'écarte de sa tête ET le compte est un placeholder : c'est le compte
    qui doit être nommé, parce que sa vérification précède la construction
    qui lit HEAD."""
    from openinterests.research.machine import probe as R

    def identite_trop_permissive(**_kw):
        return {"local": I.LOCAL_PASS, "why": [], "agent_address": AGENT,
                "account_address": "0x0", "distinct": True,
                "testnet_authorization": I.TESTNET_NOT_RUN}

    def refuse(*_a, **_k):
        raise ExecutionRefusal("l'arbre s'écarte de sa tête")

    monkeypatch.setattr(I, "check", identite_trop_permissive)
    monkeypatch.setattr(R, "_head", refuse)
    with pytest.raises(ExecutionRefusal) as leve:
        PR.run(network="testnet", candidate=CAND, env=_env(), derive=_derive,
               dependencies=_pins(), directory=tmp_path / "t",
               transport=Transport(), scenario=lambda n, **_k: {"ok": True},
               out=lambda *_a: None)
    assert "compte non exploitable" in str(leve.value), leve.value


# ============================================================================
# UN `RUN` EXIGE DES RÉSULTATS, PAS DES APPELS QUI NE LÈVENT PAS
# ============================================================================

@pytest.mark.parametrize("rendu", [None, "ok", 1, [], object()])
def test_a_scenario_that_returns_nothing_interpretable_blocks(tmp_path,
                                                              rendu):
    """§5 — ne rien lever n'est pas avoir mesuré.

    Un mécanisme qui rend `None` — parce qu'il n'est pas écrit, parce qu'il
    a avalé son erreur — laissait la campagne finir sur `RUN` avec dix noms
    « tentés », indiscernable d'une campagne complète.
    """
    report = _run(tmp_path, transport=Transport(),
                  scenario=lambda nom, **_k: rendu)
    assert report["verdict"] == PR.BLOCK
    assert report["state"] == PR.ARMED
    assert report["armed_on"] == "C1a"
    assert report["results"] == {}


def test_a_run_verdict_carries_the_results_of_every_scenario(tmp_path):
    """… et le jumeau : un `RUN` porte un résultat interprétable POUR
    CHACUN des dix. Sans lui, « aucun résultat » et « dix résultats » se
    liraient pareil."""
    report = _run(tmp_path, transport=Transport(),
                  scenario=lambda nom, **_k: {"ok": True, "scenario": nom})
    assert report["verdict"] == PR.RUN
    assert sorted(report["results"]) == sorted(PR.SCENARIOS)
    assert all(isinstance(v, dict) for v in report["results"].values())


# ============================================================================
# LE VERDICT D'AUTORISATION A UNE SEULE SOURCE
# ============================================================================

def test_the_testnet_verdict_has_exactly_one_source(tmp_path):
    """§2 — une seconde définition divergerait le jour où l'une bouge. Le
    pilote n'en écrit aucune : il IMPORTE celle du contrôle d'identité, et
    ce test refuse toute chaîne `TESTNET…` née dans `probe_run`."""
    # LE MOT SEUL NE SUFFIT PAS À DÉSIGNER UN VERDICT : `ALLOWED_NETWORK`
    # vaut « testnet » et n'est pas une autorisation. Ce qu'on cherche est
    # une chaîne de la FORME d'un verdict d'autorisation.
    propres = {v for k, v in vars(PR).items()
               if isinstance(v, str) and "TESTNET_AUTHORIZATION" in v.upper()}
    assert propres <= {I.TESTNET_NOT_RUN}, sorted(propres)
    report = _run(tmp_path, transport=Transport())
    assert report["identity"]["testnet_authorization"] is I.TESTNET_NOT_RUN


# ============================================================================
# CE QUI ATTEINT LE TRANSCRIPT EST CE QUI A TOURNÉ
# ============================================================================

def test_the_transcript_genesis_names_the_real_commit_and_account(tmp_path):
    """§3 — le genesis lie le code, le compte et la tentative. Vérifier que
    les placeholders sont REFUSÉS ne dit pas que les vraies valeurs sont
    ÉCRITES : ce sont deux propriétés, et seule la seconde rend une
    tentative rattachable."""
    import json
    directory = tmp_path / "tentative"
    _run(tmp_path, transport=Transport(), directory=directory)
    lignes = [json.loads(l) for l
              in (directory / "transcript.jsonl")
              .read_text(encoding="utf-8").splitlines() if l]
    genesis = lignes[0]
    assert genesis["kind"] == "genesis"
    assert genesis["code_sha256"] == COMMIT
    assert genesis["account"] == COMPTE
    assert genesis["network"] == "testnet"
    assert genesis["attempt"] == PR.ATTEMPT_ID


def test_the_derivation_seam_is_required_and_loads_no_library():
    """§6 — l'absence du seam échoue EXPLICITEMENT, et sans charger la
    bibliothèque réelle. Un paramètre obligatoire aurait rendu une
    `TypeError` nue ; un défaut valant la vraie dérivation aurait importé
    une bibliothèque de cryptographie là où personne ne l'a demandée."""
    import sys
    avant = "eth_account" in sys.modules
    with pytest.raises(ExecutionRefusal) as leve:
        I.check(env=_env())
    assert "seam de dérivation" in str(leve.value)
    assert ("eth_account" in sys.modules) == avant
