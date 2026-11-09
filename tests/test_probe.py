"""LE RUNNER DE SONDE DE CLASSE C — ce qu'il planifie, ce qu'il publie.

`MACHINE-V2.md` §2ter.5 (classe C) et §2quater.6 point 4 ; contrat de preuve
L3 v1.2 + addendum 1.3, tranche **L3-1** (§9.1).

CE QUI A ÉTÉ RETIRÉ, ET POURQUOI CE N'EST PAS REMPLACÉ
--------------------------------------------------------
La version précédente acceptait des MESURES fournies par l'appelant et les
validait champ par champ. La revue a nommé la frontière de confiance : un
validateur de dictionnaires, si minutieux soit-il, valide ce que l'appelant
a bien voulu écrire. Il ne mesure rien — il vérifie une rédaction.

La moitié « preuve » est donc **retirée, pas remplacée** (contrat §9.1). Le
runner publie ce qu'il sait vraiment : le plan, les identités, les cinq
champs de traçabilité, et **chaque scénario non mesuré**. La lecture d'un
répertoire de tentative — la seule source qui puisse porter une preuve —
est la tranche L3-2, et elle n'est pas ici.

D'où la propriété centrale de ce fichier : **aucun chemin ne permet à un
appelant de faire dire « pass » à ce runner**. Il n'y a plus de porte
d'entrée du tout.

ET LA TABLE DE GEL, MAINTENANT À QUATRE EMPREINTES
---------------------------------------------------
`execution.py`, `hl_transport.py`, `safety.py` — gelés par L1 et L2 — et
`withdrawal_policy.py`, gelé par ce lot.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import probe as R              # noqa: E402
from openinterests.research.machine.execution import \
    ExecutionRefusal                                               # noqa: E402

CAND = "M1-C1-V2"
ACCOUNT = "0x00000000000000000000000000000000000000ff"

#: Les scénarios de classe C, recopiés de §2ter.5, plus la sonde de mise à
#: plat de §2quater.2.3 *(b)*. La table est ici pour être comparée à celle
#: du code : deux copies qui divergent se voient.
CLASS_C = ("repos-annule", "repos-accuse-perdu", "remplissage-clos",
           "concurrence", "flat")

MACHINE = Path(__file__).resolve().parents[1] / \
    "src/openinterests/research/machine"

#: LE FICHIER ENCORE ÉPINGLÉ OCTET POUR OCTET : la politique de retrait,
#: dont la porte pré-live tire la preuve que la clé d'agent n'est jamais la
#: clé maître (`docs/CONTRAT-CAPITAL.md`) — toute modification reste une
#: décision de Vincent.
#:
#: `execution.py`, `hl_transport.py` et `safety.py` NE LE SONT PLUS (révision
#: vivante du 2026-10-02, `docs/history/MACHINE-V2.md`) : « L1 + L2 inchangés
#: (bytes) » était le critère du lot de la sonde testnet (§2quater.6, L3),
#: clos le 2026-09-21 ; depuis, `docs/LIVRAISON.md` ne gèle par empreinte que
#: le contrat de capital et les protocoles, « et rien d'autre ». Une
#: modification de ces fichiers se prouve selon son niveau de risque : tests
#: nommés et mutations ciblées tuées pour un usage testnet ; campagne complète
#: sur le SHA candidat avant tout usage en capital réel.
FROZEN = {
    "withdrawal_policy.py":
        "0a88047ea9cb05435651c777c1ab103410308812ff775b11853d941d6161cf68",
}

#: CE QUE L'EMPREINTE RETIRÉE GARANTISSAIT, TENU AUTREMENT : chaque fichier
#: du noyau d'exécution reste muté par la campagne, donc toute régression de
#: ses protections fait tomber une mutation catalogue au gate de capital.
EXECUTION_LAYER = ("execution.py", "hl_transport.py", "safety.py")


def _plant(tree, files=(("probe.py", "VERSION = 1\n"),)):
    """Un dépôt local, propre, avec un commit — l'arbre minimal sur lequel
    une sonde a le droit de tourner."""
    common = ["-c", "user.name=t", "-c", "user.email=t@l",
              "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]
    for name, body in files:
        target = Path(tree) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    for argv in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "un"]):
        done = subprocess.run(["git", *common, *argv], cwd=str(tree),
                              capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
    return Path(tree)


@pytest.fixture(autouse=True)
def _an_arbitrary_clean_tree(tmp_path_factory, monkeypatch):
    """LES TESTS DE CE FICHIER TOURNENT SUR UN ARBRE PROPRE À EUX.

    La sonde refuse désormais de publier un commit quand l'arbre s'écarte de
    HEAD : sans cela, le SHA publié n'identifie pas le code exécuté. Or un
    dépôt de développement est presque toujours modifié — laisser ces tests
    lire le dépôt réel ferait dépendre leur verdict de l'état du poste au
    lieu du code. Les tests qui veulent un arbre SALE en construisent un.
    """
    monkeypatch.setattr(R, "_TREE", _plant(tmp_path_factory.mktemp("arbre")))


def _probe(**kw):
    kw.setdefault("candidate", CAND)
    kw.setdefault("network", "testnet")
    kw.setdefault("account", ACCOUNT)
    return R.Probe(**kw)


# ============================================================================
# La séquence — celle de la spec, et rien d'autre
# ============================================================================

def _identites(step) -> dict:
    """Les identités d'un scénario, par rôle. Le plan porte désormais des
    INTENTIONS complètes — `cloid`, coin, sens, règles, `reduce_only`,
    règle d'accusé — et non plus une table de `cloid` : les tests lisent
    donc ce que le plan dit, pas ce qu'il disait."""
    return {i["role"]: i["cloid"] for i in step["intentions"]}


def test_the_plan_covers_every_class_c_scenario_and_nothing_else():
    """§2quater.6 point 4 — « AUCUNE SONDE HORS CLASSE C ». Un scénario de
    plus serait une sonde que personne n'a autorisée ; un scénario de moins
    serait une propriété dont l'exécuteur dépend et qu'on n'aura pas
    mesurée."""
    assert tuple(step["scenario"] for step in _probe().plan) == CLASS_C


def test_the_order_of_the_scenarios_is_the_one_the_readings_require():
    """L'ORDRE N'EST PAS COSMÉTIQUE. Les deux chemins de repos viennent
    avant le chemin de remplissage — ils n'ouvrent aucune position, donc
    ils ne peuvent pas gêner celui qui en ouvre une. Et la sonde de mise à
    plat vient EN DERNIER, parce qu'elle arme le coupe-circuit : après
    elle, plus aucune ouverture n'est permise."""
    order = [step["scenario"] for step in _probe().plan]
    assert order.index("repos-annule") < order.index("remplissage-clos")
    assert order.index("repos-accuse-perdu") < order.index("remplissage-clos")
    assert order[-1] == "flat"


def test_no_scenario_borrows_the_identity_of_another():
    """PLUS AUCUN EMPRUNT, et la table qui l'autorisait est VIDE.

    C3 se mesurait sur le `cloid` de C1d : la latence d'indexation est
    désormais publiée par le chemin de repos qui la produit, sur sa propre
    identité. Un emprunt qui reviendrait sans passer par `BORROWS`
    rendrait deux scénarios indiscernables dans les mesures, et le noyau
    refuserait le second envoi (P8).
    """
    assert R.BORROWS == {}
    plan = {step["scenario"]: _identites(step) for step in _probe().plan}
    tous = [(name, cloid) for name, ids in plan.items()
            for cloid in ids.values()]
    assert len({c for _n, c in tous}) == len(tous), tous
    assert all(isinstance(c, str) and c.startswith("0x") for _n, c in tous)


def test_the_filled_path_carries_its_entry_and_its_reduce_only_close():
    """§5.3 — « la clôture reduce-only est une intention SUPPLÉMENTAIRE à
    l'intérieur du scénario, jamais un nouveau scénario ; chaque ordre
    d'entrée et de clôture a son propre `cloid` et son propre `oid` »."""
    plan = {step["scenario"]: _identites(step) for step in _probe().plan}
    fil = plan["remplissage-clos"]
    assert set(fil) == {"open", "close"}
    assert fil["open"] != fil["close"]


def test_no_scenario_expects_a_fill_from_an_order_that_rests():
    """LE DÉFAUT D'ORIGINE, FERMÉ SUR LA DONNÉE ET NON SUR LA PROSE.

    `C1a` exigeait qu'un achat placé à la moitié du marché « se remplisse »
    et `C1c` qu'il se remplisse à moitié : deux prédicats qui ne pouvaient
    pas devenir vrais. Le vérifier sur `WHAT` reviendrait à écrire une
    expression régulière, et un scénario revenu sous un autre libellé
    passerait. On le vérifie donc sur `EXPECTS` et sur la POSTURE — deux
    valeurs, pas deux phrases.
    """
    plan = _probe().plan
    _census(plan)
    vus = 0
    for step in plan:
        if R.EXPECTS[step["scenario"]] != "executed":
            continue
        for intention in step["intentions"]:
            if intention["reduce_only"]:
                continue
            assert intention["tif"] not in R.RESTING_TIF, intention
            assert R.FACTOR_BY_TIF[intention["tif"]] is R.CROSSING_FACTOR, \
                intention
            vus += 1
    assert vus == 1, "aucune intention traversante : le test ne prouve rien"


#: LE RECENSEMENT DU CONTRAT, écrit ici en toutes lettres : par scénario,
#: les rôles attendus, dans l'ordre. Une boucle sur un plan vide ne
#: s'exécute pas et son test reste VERT — c'est la panne muette du 13 août
#: transposée aux tests. On établit donc d'abord ce qu'il DOIT y avoir, et
#: on boucle ensuite.
CENSUS = {"repos-annule": ("open", "close"),
          "repos-accuse-perdu": ("open", "close"),
          "remplissage-clos": ("open", "close"),
          "concurrence": ("open", "close"),
          "flat": ("open",)}


def _census(plan) -> int:
    """Le nombre d'intentions du plan, APRÈS avoir établi qu'il en a.

    Rend le total pour que l'appelant puisse le rapprocher de ses propres
    comptes : un test qui aurait vu moins d'intentions qu'il n'y en a
    passerait aussi silencieusement qu'un test qui n'en a vu aucune.
    """
    assert plan, "le plan est vide : toute boucle qui suit serait muette"
    vu = {step["scenario"]: tuple(i["role"] for i in step["intentions"])
          for step in plan}
    assert vu == CENSUS, sorted(set(vu.items()) ^ set(CENSUS.items()))
    return sum(len(roles) for roles in vu.values())


def test_the_plan_carries_the_scenarios_and_the_intentions_the_contract_names():
    """LE RECENSEMENT, ÉTABLI POSITIVEMENT ET UNE FOIS.

    Cinq scénarios, et par scénario le nombre et les rôles attendus : le
    chemin de remplissage porte sa clôture reduce-only, les deux chemins de
    repos et la concurrence une clôture CONDITIONNELLE — émise seulement
    si une position existe (addendum 1.7 §3) —, la sonde de mise à plat
    une seule ouverture, parce que sa sortie est celle que L2 minte. Sans
    ce constat, chaque boucle des tests suivants pourrait ne rien
    parcourir.
    """
    assert _census(_probe().plan) == 9


def test_each_intention_matches_its_row_field_by_field():
    """LA STRUCTURE POSITIONNELLE DE LA TABLE, TENUE NOMMÉMENT.

    `INTENTIONS` est une table de TUPLES : rôle, sens, `reduce_only`,
    règle d'accusé, `tif`. Rien dans un tuple ne dit à quoi sert sa troisième
    place, et un réordonnancement silencieux ferait passer les tests qui
    ne regardent qu'un champ à la fois. On confronte donc, champ par champ
    et par son NOM, chaque intention du plan à la ligne qui l'a produite.
    """
    plan = _probe().plan
    _census(plan)
    vus = 0
    for step in plan:
        lignes = R.INTENTIONS[R.BORROWS.get(step["scenario"],
                                            step["scenario"])]
        assert len(step["intentions"]) == len(lignes), step["scenario"]
        for intention, (role, side, reduce_only, delivery, tif) in zip(
                step["intentions"], lignes):
            assert intention["role"] == role
            assert intention["side"] == side
            assert intention["reduce_only"] is reduce_only
            assert intention["delivery"] == delivery
            assert intention["tif"] == tif
            vus += 1
    assert vus == 9, vus


def test_the_facts_table_is_closed_and_names_each_r7_fact_exactly_once():
    """LES NEUF FAITS DE §2ter.5 (R7), CHACUN PORTÉ PAR UN SCÉNARIO ET UN
    SEUL — addendum 1.7 §2 et §3.

    C'est la table que le rapport classe, fait par fait. Un fait porté
    deux fois serait classé deux fois ; un fait absent serait « non
    mesuré » sans qu'aucun scénario ne l'ait jamais visé ; un fait hors de
    §2ter.5 serait une mesure que la spécification ne nomme pas. Et la
    prose de `WHAT` — ce que la ligne `plan` du transcript porte — se
    DÉRIVE de cette table : deux rédactions du même fait divergent.
    """
    tous = [fait for faits in R.FACTS.values() for fait in faits]
    assert len(tous) == 9 and len(set(tous)) == 9, tous
    assert set(R.FACTS) == set(R.SCENARIOS)
    assert R.FACTS["repos-annule"] == ("C1-repos",)
    assert R.FACTS["repos-accuse-perdu"] == ("C1-repos-sans-accusé", "C3",
                                             "C4-repos")
    assert R.FACTS["remplissage-clos"] == ("C1-exécutable", "C2",
                                           "C4-après-fill")
    assert R.FACTS["concurrence"] == ("C4-concurrence",)
    assert R.FACTS["flat"] == ("sonde de mise à plat §2ter.2.6",)
    for nom, faits in R.FACTS.items():
        assert R.WHAT[nom] == R._named(faits), nom
    assert R._named(("a", "b", "c")) == "a, b et c"
    # ET LES ANCIENNES ÉTIQUETTES NE REVIENNENT PAS SOUS UN AUTRE NOM :
    # R7 les a retirées, pas redéfinies.
    for retiree in ("C1a", "C1b", "C1c", "C1d", "C4a", "C4b", "C4c"):
        assert retiree not in tous


def test_each_opening_carries_a_tif_the_port_knows_how_to_price():
    """UN `tif` QUE LE PORT NE SAIT PAS PRIXER NE PART PAS.

    La garde précédente n'admettait que les `tif` qui REPOSENT : elle
    fermait le seul chemin capable de produire une exécution. La table
    consultée est désormais celle-là même que le port lit pour choisir son
    facteur — une seconde liste divergerait le jour où l'une bouge.
    """
    plan = _probe().plan
    _census(plan)
    tifs = set()
    for step in plan:
        for intention in step["intentions"]:
            if intention["reduce_only"]:
                assert intention["tif"] is None, intention
                continue
            assert intention["tif"] in R.FACTOR_BY_TIF, intention
            tifs.add(intention["tif"])
    assert tifs == {"Alo", "Ioc"}, tifs


def test_the_plan_refuses_a_tif_the_port_cannot_price(monkeypatch):
    """… et ce n'est pas une convention d'écriture : le plan REFUSE. Une
    table qu'on peut changer sans que rien ne proteste n'est pas fermée."""
    faussee = dict(R.INTENTIONS)
    faussee["repos-annule"] = (("open", 1, False, "kept", "Fok"),)
    monkeypatch.setattr(R, "INTENTIONS", faussee)
    with pytest.raises(ExecutionRefusal) as leve:
        _probe()
    assert "Fok" in str(leve.value)


def test_an_opening_prices_off_the_mark_and_a_close_is_a_reduce_only_market():
    """LES RÈGLES, PAS LES NOMBRES. Une quantité ou un prix écrits dans le
    plan seraient des faits de marché inventés hors ligne ; le plan dit
    LAQUELLE des règles s'applique, et la valeur se résout à l'exécution.
    """
    plan = _probe().plan
    _census(plan)
    for step in plan:
        for intention in step["intentions"]:
            assert intention["quantity_rule"] == R.QUANTITY_RULE
            attendue = (R.PRICE_RULE_CLOSE if intention["reduce_only"]
                        else R.PRICE_RULE_OPEN)
            assert intention["price_rule"] == attendue, intention
            for cle, valeur in intention.items():
                if cle == "reduce_only":
                    continue
                assert not isinstance(valeur, bool), (cle, valeur)


def test_the_delivery_rule_is_a_closed_string_never_a_boolean():
    """§3.4 — `kept` ou `discarded`, et rien d'autre. Un booléen serait une
    conclusion déguisée en donnée, et la ligne `plan` le refuserait."""
    plan = _probe().plan
    _census(plan)
    valeurs = {i["delivery"] for s in plan for i in s["intentions"]}
    assert valeurs <= {"kept", "discarded"}
    assert "discarded" in valeurs, \
        "aucun accusé perdu : le chemin qui le mesure a disparu"


def test_the_plan_is_deterministic():
    """Un plan tiré au sort ne se rejoue pas, et une mesure qu'on ne peut
    pas rejouer ne vaut que pour l'exécution qui l'a produite."""
    assert _probe().plan == _probe().plan


def test_two_networks_never_share_an_identity():
    """Une mesure de testnet et une mesure de mainnet qui partageraient un
    `cloid` seraient impossibles à distinguer dans le registre."""
    def cloids(network):
        return {i["cloid"] for s in _probe(network=network).plan
                for i in s["intentions"]}

    assert cloids("testnet").isdisjoint(cloids("mainnet"))


# ============================================================================
# L'APPELANT N'A AUCUNE PORTE D'ENTRÉE
# ============================================================================

#: LA LISTE BLANCHE — ce que la sonde accepte, écrit en toutes lettres.
#:
#: Elle remplace une liste NOIRE de noms (`measure`, `proof`, `verdict`,
#: `status`, `fills`, `oids`…), et le gate QA a eu raison de la refuser :
#: un paramètre ajouté demain sous un nom non listé — `outcome`, `payload`,
#: `snapshot`, `pre_filled`, `answer` — ferait entrer une conclusion fournie
#: par l'appelant, exactement le canal que ce fichier prétend fermer, et le
#: test resterait VERT. Une assertion sur du texte ne tient pas une
#: propriété.
#:
#: Ici, tout paramètre absent de la liste est refusé quel que soit son nom,
#: et l'ajouter oblige à venir l'écrire — donc à le faire relire.
ADMITTED_PARAMETERS = {"candidate", "network", "account", "run", "now"}


def test_the_constructor_accepts_exactly_what_is_written_and_nothing_else():
    """LA FRONTIÈRE DE CONFIANCE, TENUE PAR UNE LISTE BLANCHE.

    Un validateur de dictionnaires valide ce que l'appelant a bien voulu
    écrire : il vérifie une rédaction, il ne mesure rien. La seule façon de
    fermer ça est qu'il n'existe AUCUN paramètre par lequel une conclusion
    puisse entrer — et « aucun » se prouve en énumérant ceux qui restent,
    pas en devinant les noms qu'une conclusion pourrait prendre.
    """
    taken = set(inspect.signature(R.Probe.__init__).parameters) - {"self"}
    assert taken == ADMITTED_PARAMETERS, sorted(taken ^ ADMITTED_PARAMETERS)


#: CE QUE CHAQUE MÉTHODE PUBLIQUE ACCEPTE, écrit en toutes lettres. La
#: version L3-1 exigeait l'ensemble VIDE partout ; L3-2 ouvre `attempt` sur
#: `report`, et rien d'autre. L'écrire ici est ce qui oblige à venir le
#: relire le jour où une seconde porte s'ouvrirait.
PUBLIC_METHODS = {"report": {"attempt"}}


def test_no_public_method_of_the_probe_takes_anything_unwritten():
    """Et pas de porte dérobée après la construction : une méthode publique
    n'accepte que ce qui est écrit ci-dessus. Un argument de plus, quel que
    soit son nom, serait un canal par lequel une conclusion entrerait."""
    for name, member in vars(R.Probe).items():
        if name.startswith("_") or not callable(member):
            continue
        taken = set(inspect.signature(member).parameters) - {"self"}
        assert taken == PUBLIC_METHODS[name], (name, sorted(taken))
    assert set(PUBLIC_METHODS) == {
        name for name, member in vars(R.Probe).items()
        if not name.startswith("_") and callable(member)}


def test_the_report_takes_a_directory_and_nothing_else():
    """L3-2 OUVRE UNE SEULE PORTE, ET C'EST UN CHEMIN.

    Le rapport lit désormais un répertoire de tentative — la seule source
    qui puisse porter une preuve (§4.4). Un CHEMIN n'est pas une
    conclusion : ce qui sera publié est lu sur le disque, jamais fourni.
    La liste blanche s'ouvre donc d'un cran, et d'un seul : tout autre
    paramètre, quel que soit son nom, reste refusé.
    """
    assert list(inspect.signature(R.Probe.report).parameters) == \
        ["self", "attempt"]


#: TOUT CE QUI EST PUBLIC ET APPELABLE DANS LE MODULE, sans exception et
#: sans filtre.
#:
#: La version précédente ne regardait que les appelables DÉFINIS dans
#: `probe` ou dans `execution` : un appelable public importé d'ailleurs —
#: `wiring`, `withdrawal_policy`, ou n'importe quoi — était silencieusement
#: exclu du constat, donc absent des deux côtés de l'égalité, donc invisible.
#: Le gate QA a eu raison : un filtre implicite est une liste noire
#: déguisée, et il laissait une porte d'entrée que ce test prétendait
#: fermer.
#:
#: Ici il n'y a plus de filtre du tout. Chaque nom public appelable est
#: écrit avec ce qu'il accepte, quelle que soit son origine — y compris
#: `Path`, importé de la bibliothèque standard. Ce qui n'est pas écrit fait
#: rougir.
MODULE_CALLABLES = {
    "Probe": {"candidate", "network", "account", "run", "now"},
    "client_id": {"candidate", "coin", "boundary", "intent"},
    "ExecutionRefusal": {"message", "outcome"},
    "Path": {"args", "kwargs"},
    # `MappingProxyType` est la vue en lecture seule qui rend le plan
    # IMMUABLE. C'est un type de la bibliothèque standard, sans signature
    # introspectable — il est écrit ici plutôt qu'exclu par un filtre, et
    # ce fichier a déjà payé une fois pour avoir filtré au lieu d'écrire.
    "MappingProxyType": None,
    # `Mapping` est la classe abstraite par laquelle la projection reconnaît
    # un objet JSON : `dict` ET `MappingProxyType`, sans les énumérer. Elle
    # est importée, donc publique, donc écrite ici.
    "Mapping": set(),
    # LA FRONTIÈRE DE PUBLICATION. Ce n'est pas une porte d'entrée : elle
    # ne prend qu'un plan et ne rend qu'une projection — rien de ce qu'un
    # appelant fournit ne peut devenir une preuve, et elle refuse tout ce
    # qui n'a pas de forme JSON au lieu de le convertir.
    "publishable_plan": {"plan"},
}


def test_no_public_callable_of_the_module_is_a_back_door():
    """Et il n'y a pas de porte dérobée au niveau du module non plus —
    aucune, pas seulement celles qui viennent des modules qu'on avait pensé
    à regarder."""
    found = {}
    for name, member in vars(R).items():
        if name.startswith("_") or not callable(member):
            continue
        try:
            found[name] = set(inspect.signature(member).parameters) - {"self"}
        except ValueError:
            # Un type natif sans signature : on l'inscrit quand même, avec
            # `None`. L'exclure serait le filtre implicite que ce test
            # existe pour interdire.
            found[name] = None
    assert found == MODULE_CALLABLES, sorted(
        set(found) ^ set(MODULE_CALLABLES)) or [
            (n, sorted(found[n] ^ MODULE_CALLABLES[n]))
            for n in found if found[n] != MODULE_CALLABLES[n]]


# ============================================================================
# La publication — cinq champs, et chaque scénario non mesuré
# ============================================================================

def test_the_report_publishes_the_five_required_fields():
    """§2ter.5 — « mesure publiée obligatoire : commit, run, réseau, compte
    public, date ». Une mesure sans ces cinq champs ne se revérifie pas."""
    report = _probe().report()
    for field in ("commit", "run", "network", "account", "date"):
        assert report[field], field
    assert report["network"] == "testnet"
    assert report["account"] == ACCOUNT


def test_every_scenario_is_unmeasured_and_nothing_passes():
    """LA PROPRIÉTÉ CENTRALE. Aucune tentative n'a été lue, donc l'exchange
    n'a rien dit : les cinq scénarios valent « non mesuré », et le rapport ne
    passe pas."""
    report = _probe().report()
    assert [s["scenario"] for s in report["scenarios"]] == list(CLASS_C)
    assert {s["status"] for s in report["scenarios"]} == {R.NOT_MEASURED}
    assert all(s["status"] != "pass" for s in report["scenarios"]), (
        "un scénario se déclare passé sans qu'aucune tentative ait été lue")
    assert report["complete"] is False
    assert report["passed"] is False


def test_two_reports_of_the_same_probe_say_the_same_thing():
    """Le rapport est une fonction de ce que le runner sait. Rien ne
    s'accumule d'un appel à l'autre — il n'y a rien à accumuler."""
    probe = _probe()
    assert probe.report()["scenarios"] == probe.report()["scenarios"]


def test_the_probe_reaches_no_exchange():
    """Le runner ne parle à personne. C'est ce qui permet de le prouver sans
    clé, sans réseau et sans argent — et un objet qui peut appeler
    l'exchange finit par l'appeler."""
    probe = _probe()
    probe.plan
    probe.report()
    assert not hasattr(probe, "transport")


# ============================================================================
# Le commit publié est un vrai commit, ou c'est un refus
# ============================================================================

def test_the_probe_takes_no_commit_it_reads_the_one_it_runs_on():
    """LE CONSTAT 4 DE LA REVUE. Un `commit` explicite était repris tel
    quel : `not-a-sha` était publié, et les tests annonçaient un commit qui
    n'était pas celui du code publié.

    La règle retenue est la plus courte qui ferme les deux cas : **le commit
    n'est pas un paramètre**. Il est LU sur l'arbre où la sonde tourne, et
    `_head()` refuse tout ce qui n'est pas un SHA exploitable. Un rapport ne
    peut donc revendiquer ni un commit inexistant, ni un commit différent du
    code qu'il publie.
    """
    assert "commit" not in inspect.signature(R.Probe.__init__).parameters


def test_the_published_commit_is_the_head_of_the_tree_it_runs_on():
    """Et c'est vérifiable : le champ publié est exactement ce que le dépôt
    rend pour cet arbre."""
    assert _probe().report()["commit"] == R._head()


def test_a_report_without_a_real_commit_refuses_rather_than_inventing_one(
        tmp_path):
    """§2ter.5 — le commit est l'un des cinq champs qui rendent une mesure
    revérifiable. Hors d'un dépôt git, rendre « inconnu » en silence
    publierait une traçabilité qui ressemble à une traçabilité."""
    with pytest.raises(Exception) as caught:
        R._head(root=tmp_path)
    assert "commit" in str(caught.value).lower()


class Done:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


def _git_says(monkeypatch, *, rev_parse, status):
    """Une doublure de `git` qui répond PAR VERBE.

    Une doublure qui rend la même chose aux deux appels rend le test
    insensible : `rev-parse` et `git status` ne posent pas la même question,
    et une sortie de `rev-parse` relue comme un état d'arbre ferait refuser
    la sonde pour la mauvaise raison — un oracle qui ne distingue plus rien.
    """
    def run(argv, **kw):
        return status if "status" in argv else rev_parse

    monkeypatch.setattr(R.subprocess, "run", run)


@pytest.mark.parametrize("output", ["", "   ", "pas-un-sha", "0" * 39,
                                    "0" * 41, "g" * 40])
def test_a_commit_that_is_not_a_sha_is_refused(monkeypatch, tmp_path, output):
    """Un « commit » qui n'a pas la forme d'un SHA ne rattache une mesure à
    rien. Le lire quand même publierait une traçabilité inutilisable."""
    _git_says(monkeypatch, rev_parse=Done(stdout=output), status=Done())
    with pytest.raises(ExecutionRefusal) as caught:
        R._head(root=tmp_path)
    assert "commit" in str(caught.value).lower(), (
        "refusé, mais pas pour la forme du commit")


def test_a_tree_state_that_cannot_be_read_is_a_refusal(monkeypatch, tmp_path):
    """« Je n'ai pas pu regarder » n'est pas « rien n'a changé ».

    Si `git status` échoue, on ne sait PAS si l'arbre correspond à sa tête.
    Prendre une sortie vide pour un arbre propre publierait un SHA dont
    personne n'a vérifié qu'il identifie le code exécuté.
    """
    _git_says(monkeypatch, rev_parse=Done(stdout="a" * 40),
              status=Done(returncode=128, stderr="fatal: not a git repository"))
    with pytest.raises(ExecutionRefusal) as caught:
        R._head(root=tmp_path)
    assert "arbre" in str(caught.value)


def test_the_commit_a_probe_publishes_is_the_one_it_runs_on(tmp_path):
    """Et le chemin nominal : dans un dépôt propre, le commit publié est
    celui de la tête. C'est ce qui rattache une mesure à un code."""
    head = R._head(root=_plant(tmp_path))
    assert len(head) == 40 and all(c in "0123456789abcdef" for c in head)


# ============================================================================
# … et le SHA publié doit identifier le code EXÉCUTÉ
# ============================================================================

def test_a_tree_that_no_longer_matches_its_head_publishes_no_commit(tmp_path):
    """LE CONSTAT 2 DE LA SECONDE REVUE. `git rev-parse HEAD` ne dit rien de
    l'arbre : dans un dépôt où un fichier suivi est modifié sans être
    committé, HEAD ne bouge pas. Le rapport annonçait alors le commit
    précédent alors que le code exécuté était un autre — la traçabilité
    ressemblait à une traçabilité.

    Un SHA qui n'identifie pas le code exécuté ne rattache rien : c'est un
    refus.
    """
    tree = _plant(tmp_path)
    assert R._head(root=tree), "la mise en scène est fausse : arbre non propre"
    (tree / "probe.py").write_text("VERSION = 2\n", encoding="utf-8")
    with pytest.raises(ExecutionRefusal) as caught:
        R._head(root=tree)
    assert "probe.py" in str(caught.value)


def test_a_tracked_file_that_disappeared_is_a_departure(tmp_path):
    """Une suppression change le code exécuté autant qu'une modification."""
    tree = _plant(tmp_path)
    (tree / "probe.py").unlink()
    with pytest.raises(ExecutionRefusal):
        R._head(root=tree)


def test_a_file_nobody_tracks_is_a_departure_too(tmp_path):
    """Un fichier non suivi peut être un module importé : l'arbre exécuté
    n'est plus celui de HEAD, et personne ne pourra le reconstituer."""
    tree = _plant(tmp_path)
    (tree / "greffon.py").write_text("X = 1\n", encoding="utf-8")
    with pytest.raises(ExecutionRefusal) as caught:
        R._head(root=tree)
    assert "greffon.py" in str(caught.value)


def test_what_a_campaign_writes_is_not_a_departure(tmp_path):
    """Et la règle ne doit pas interdire la production NORMALE : une
    campagne écrit ses transcripts. Les chemins de sortie déclarés — et eux
    seuls — ne comptent pas comme un écart."""
    tree = _plant(tmp_path)
    for name in ("data/probe/transcript.jsonl", "data/probe/mesures.json"):
        cible = tree / name
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text("{}\n", encoding="utf-8")
    assert len(R._head(root=tree)) == 40


def test_the_written_paths_are_declared_and_narrow():
    """Les chemins tolérés sont ÉCRITS, pas devinés : une liste large
    rouvrirait le constat en entier."""
    assert R.WRITTEN == ("data/probe/",)


# ============================================================================
# La table de gel — quatre empreintes
# ============================================================================

@pytest.mark.parametrize("name", sorted(FROZEN))
def test_the_frozen_files_are_untouched_byte_for_byte(name):
    """La politique de retrait (contrat §7.1) : une entrée VOULUE casse
    cette empreinte — c'est précisément ce qui force la décision relue."""
    got = hashlib.sha256((MACHINE / name).read_bytes()).hexdigest()
    assert got == FROZEN[name], (
        f"{name} a changé ({got} != {FROZEN[name]}) — épinglé octet pour "
        "octet ; si le changement est voulu, c'est une décision à porter, "
        "pas un effet de bord")


@pytest.mark.parametrize("name", EXECUTION_LAYER)
def test_the_execution_layer_stays_under_the_mutation_campaign(name):
    """La preuve qui remplace l'empreinte (`docs/LIVRAISON.md`) : chaque
    fichier du noyau d'exécution est porté par la campagne de mutations et
    muté par elle — une modification de ses protections est donc mesurée au
    gate de capital, sur le SHA candidat, au lieu d'être interdite."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import mutate_execution
    chemin = f"{mutate_execution.MODULE}/{name}"
    assert chemin in mutate_execution.CARRIED
    assert any(m["file"] == chemin for m in mutate_execution.MUTATIONS)


# ============================================================================
# LE RAPPORT LIT UN RÉPERTOIRE DE TENTATIVE — jamais un dictionnaire
# ============================================================================
#
# C'est l'objet de la tranche L3-2 (§9.2, ligne 3). La moitié « preuve »
# avait été RETIRÉE, pas remplacée, parce qu'un validateur de dictionnaires
# valide ce que l'appelant a bien voulu écrire. Ce qui la remplace n'est pas
# un validateur plus sévère : c'est une SOURCE différente — un répertoire de
# tentative, écrit par l'enregistreur posé sur les verbes du transport.
#
# La distinction tient à une chose : un chemin ne porte aucune conclusion.
# Tout ce que le rapport publie de la tentative est LU, et se démontre lu
# parce que modifier le fichier change ce qui est publié.

from openinterests.research.machine import transcript as T          # noqa: E402

PLAN_SHA = "b" * 64
POLICY_SHA = "c" * 64


def _attempt(tmp_path, name="tentative"):
    """Un répertoire de tentative portant un transcript réel et relisible."""
    directory = tmp_path / name
    recorder = T.Recorder(
        directory=directory, code_sha256="a" * 40, plan_sha256=PLAN_SHA,
        policy_sha256=POLICY_SHA, network="testnet", account=ACCOUNT,
        run="testnet-1", attempt="1")
    asked = recorder.call("openOrders", {})
    recorder.answer(call_seq=asked["seq"], capture="sdk_decoded",
                    body={"status": "ok"})
    return directory


@pytest.mark.parametrize("fourni", [
    {"scenarios": [{"scenario": "C1a", "status": "pass"}]},
    [{"scenario": "C1a", "status": "pass"}],
    12,
    object(),
])
def test_what_is_not_a_path_is_not_an_attempt(fourni):
    """« LE RAPPORT LIT UN RÉPERTOIRE DE TENTATIVE, JAMAIS UN DICTIONNAIRE. »

    Le refus porte sur le TYPE et il est une liste blanche : seuls `str` et
    `Path` passent. Refuser nommément les dictionnaires laisserait entrer la
    liste, l'objet, le namedtuple — et la conclusion fournie rentrerait par
    le nom auquel personne n'avait pensé, ce que le gate QA a déjà reproché
    une fois à ce fichier.
    """
    with pytest.raises(ExecutionRefusal):
        _probe().report(attempt=fourni)


def test_an_attempt_directory_that_is_not_there_is_a_refusal(tmp_path):
    """Un répertoire absent n'est pas un répertoire vide. « Je ne peux pas
    lire » n'est pas « il n'y a rien » : le premier est un refus, le second
    est une mesure."""
    with pytest.raises(ExecutionRefusal):
        _probe().report(attempt=tmp_path / "jamais-creee")


def test_an_empty_attempt_directory_leaves_the_ten_scenarios_unmeasured(
        tmp_path):
    """§9.4 — « hors ligne, avec un répertoire de tentative VIDE, les dix
    scénarios valent non mesuré ». C'est la règle d'arrêt de la tranche,
    tenue par un test plutôt que par une intention."""
    vide = tmp_path / "vide"
    vide.mkdir()
    report = _probe().report(attempt=vide)
    assert {s["status"] for s in report["scenarios"]} == {R.NOT_MEASURED}
    assert report["complete"] is False and report["passed"] is False
    assert report["attempt"]["transcripts"] == []
    assert report["attempt"]["status"] == R.ATTEMPT_EMPTY


def test_a_witness_that_wrote_nothing_is_not_a_witness_nobody_asked_for(
        tmp_path):
    """« PAS DEMANDÉ » ET « RIEN ÉCRIT » NE SONT PAS LE MÊME FAIT.

    Un enregistreur branché qui tourne et n'écrit aucun fichier remonterait,
    sans cette distinction, le même statut qu'un appel où aucun témoin
    n'était branché du tout : vert par absence, indistinguable en aval.
    C'est le défaut du 13 août — six pannes vertes parce que rien ne
    parlait — et le docstring de `_read_attempt` l'annonçait déjà sans que
    le code le tienne : « un répertoire absent est un refus, un répertoire
    vide est une MESURE ».
    """
    vide = tmp_path / "tourne-mais-muette"
    vide.mkdir()
    rien_demande = _probe().report()["attempt"]
    rien_ecrit = _probe().report(attempt=vide)["attempt"]
    assert rien_demande["status"] == R.ATTEMPT_NONE
    assert rien_ecrit["status"] == R.ATTEMPT_EMPTY
    assert rien_demande["status"] != rien_ecrit["status"]
    # Et les deux restent NON MESURÉS : distinguer n'est pas conclure.
    for lu in (_probe().report(), _probe().report(attempt=vide)):
        assert {s["status"] for s in lu["scenarios"]} == {R.NOT_MEASURED}
        assert lu["passed"] is False


def test_a_transcript_present_but_empty_is_a_mute_witness(tmp_path):
    """LE CAS CONCRET DE L'INCIDENT, et le répertoire ne suffisait pas.

    Distinguer « absent » de « muet » au niveau du RÉPERTOIRE laisse passer
    le cas qui est arrivé : un fichier CRÉÉ, zéro octet écrit. Il entrait
    dans les mesures et se classait `rompue` — ce qui dit « la chaîne ne se
    relit pas », pas « rien n'a été écrit ». Une troncature et un silence
    total ne sont pas le même fait.
    """
    muette = tmp_path / "muette"
    muette.mkdir()
    (muette / "transcript.jsonl").write_text("", encoding="utf-8")
    lu = _probe().report(attempt=muette)["attempt"]
    assert lu["status"] == R.ATTEMPT_EMPTY
    assert lu["transcripts"][0]["lines"] == 0
    assert lu["transcripts"][0]["bytes"] == 0


def test_a_mute_file_beside_a_written_one_is_not_an_empty_attempt(tmp_path):
    """… ET LE JUMEAU, qui empêche de tout appeler « muet ». Un transcript
    vide À CÔTÉ d'un transcript écrit n'est pas un témoin qui n'a rien dit :
    c'est une anomalie, et elle reste `rompue`. Sans ce test, rendre
    `ATTEMPT_EMPTY` dès qu'un fichier est vide passerait la famille
    précédente en cachant une tentative abîmée."""
    directory = _attempt(tmp_path)
    (directory / "recovery.jsonl").write_text("", encoding="utf-8")
    lu = _probe().report(attempt=directory)["attempt"]
    assert lu["status"] == R.ATTEMPT_BROKEN


def test_the_report_publishes_the_measures_of_each_transcript_it_read(
        tmp_path):
    """§4.3 — « empreinte terminale, nombre de lignes et taille en octets de
    chaque transcript de la tentative », plus la liste des incarnations.
    Sans elles, une copie committée ne se rattache à rien."""
    directory = _attempt(tmp_path)
    mesures = _probe().report(attempt=directory)["attempt"]["transcripts"]
    assert len(mesures) == 1
    seule = mesures[0]
    lignes = [json.loads(one) for one
              in (directory / "transcript.jsonl")
              .read_text(encoding="utf-8").splitlines() if one]
    assert seule["lines"] == len(lignes) == 3
    assert seule["bytes"] == (directory / "transcript.jsonl").stat().st_size
    assert seule["sha256"] == T.digest_of(lignes[-1])
    assert seule["incarnations"] == [lignes[0]["incarnation"]]
    assert seule["chain"] is True


def test_the_measures_are_read_from_the_file_and_not_supplied(tmp_path):
    """LA PREUVE QUE C'EST UNE LECTURE. Une ligne de plus dans le fichier
    change ce que le rapport publie ; un stock figé dans le code ne
    bougerait pas. Sans ce test, la famille précédente passerait contre des
    constantes."""
    directory = _attempt(tmp_path)
    avant = _probe().report(attempt=directory)["attempt"]["transcripts"][0]
    repris = T.Recorder.reopen(directory / "transcript.jsonl")
    apres = _probe().report(attempt=directory)["attempt"]["transcripts"][0]
    assert apres["lines"] == avant["lines"] + 1
    assert apres["bytes"] > avant["bytes"]
    assert apres["sha256"] != avant["sha256"]
    assert apres["incarnations"] == [avant["incarnations"][0],
                                     repris.incarnation]


def test_an_attempt_whose_chain_does_not_reread_is_published_as_broken(
        tmp_path):
    """§6.2 — « une ligne tronquée en fin de fichier est un FAIT, pas une
    erreur à corriger ». Le rapport la publie comme telle, et la tentative
    se lit `rompue` : elle n'est pas cachée, et elle ne devient pas
    silencieusement une tentative valide."""
    directory = _attempt(tmp_path)
    with open(directory / "transcript.jsonl", "a", encoding="utf-8") as fin:
        fin.write('{"seq": 44, "kind": "call", "prev_sha256": "faux"}\n')
    report = _probe().report(attempt=directory)
    assert report["attempt"]["transcripts"][0]["chain"] is False
    assert report["attempt"]["status"] == "rompue"
    assert {s["status"] for s in report["scenarios"]} == {R.NOT_MEASURED}


def test_no_attempt_directory_can_ever_make_a_scenario_pass(tmp_path):
    """LA PROPRIÉTÉ DE L3-1, TENUE APRÈS L'OUVERTURE DE LA PORTE.

    Un transcript complet et relisible ne fait toujours passer AUCUN
    scénario : les prédicats de §5 se dérivent de bornes de position nulle
    et de lectures de clôture qui ne sont pas dans cette tranche, et §6.5
    interdit de sauver quoi que ce soit d'une tentative dont on ne tient pas
    les bornes. Une porte ouverte pour lire ne doit pas devenir une porte
    par laquelle un `pass` sort.
    """
    directory = _attempt(tmp_path)
    report = _probe().report(attempt=directory)
    assert all(s["status"] != "pass" for s in report["scenarios"])
    assert report["passed"] is False and report["complete"] is False


def test_reading_an_attempt_never_writes_into_it(tmp_path):
    """Le lecteur LIT. §6.2 — « le fichier laissé par l'incarnation
    défaillante n'est jamais rouvert en écriture, ni complété, ni
    réparé »."""
    directory = _attempt(tmp_path)
    avant = {f.name: f.read_bytes() for f in sorted(directory.iterdir())}
    _probe().report(attempt=directory)
    apres = {f.name: f.read_bytes() for f in sorted(directory.iterdir())}
    assert apres == avant


# ============================================================================
# LA RÈGLE D'ARRÊT §9.4, EN UN SEUL TEST
# ============================================================================

def test_the_offline_stopping_rule_of_this_tranche_holds_end_to_end(tmp_path):
    """§9.4 — « hors ligne, avec un répertoire de tentative VIDE, les dix
    scénarios valent non mesuré ET la porte rend `NOT_RUN` ».

    Les deux moitiés sont vérifiées séparément ailleurs ; ici elles sont
    tenues ENSEMBLE, parce que la règle d'arrêt porte sur les deux à la
    fois. Une règle d'arrêt dont chaque moitié est prouvée dans un fichier
    différent n'est vérifiée nulle part en tant que règle.
    """
    from openinterests.research.machine import prelive as P
    vide = tmp_path / "vide"
    vide.mkdir()
    report = _probe().report(attempt=vide)
    assert {s["status"] for s in report["scenarios"]} == {R.NOT_MEASURED}
    assert report["passed"] is False
    gate = P.PreLiveGate(withdrawal=None, account=ACCOUNT, network="testnet")
    assert gate.withdrawal_is_refused()["outcome"] == P.NOT_RUN


# ============================================================================
# LA FRONTIÈRE DE PUBLICATION — CE QUI EN SORT EST DU JSON, OU RIEN
# ============================================================================
#
# Un rapport n'existe que pour être PUBLIÉ. Tant qu'il vit en mémoire, ses
# types n'ont pas d'importance ; à la seconde où il franchit la frontière
# JSON, un `mappingproxy`, un `Path`, un `set` ou un `NaN` le font tomber —
# et il tombe chez le lecteur, pas ici. C'est exactement ce qui est arrivé :
# le plan est devenu immuable, `plan_sha256` a été converti, `report()` ne
# l'a pas été. Le même fait écrit à deux endroits, corrigé à un seul.

NATIVES = (str, int, float, bool, type(None))


def _every_node(value, path="rapport"):
    """Chaque nœud de la structure, avec le chemin qui y mène.

    Le chemin n'est pas cosmétique : « un mappingproxy quelque part » se
    cherche à la main, `rapport.scenarios[0].intentions[1]` se corrige.
    """
    yield path, value
    if isinstance(value, dict):
        for key, sub in value.items():
            yield from _every_node(sub, f"{path}.{key}")
    elif isinstance(value, list):
        for index, sub in enumerate(value):
            yield from _every_node(sub, f"{path}[{index}]")


def _the_frontier_holds(value, quoi="la valeur"):
    """Refuse tout ce qui n'a pas de forme JSON, en NOMMANT l'endroit."""
    for path, node in _every_node(value, quoi):
        assert type(node) in (dict, list) or type(node) in NATIVES, (
            f"{path} est un {type(node).__name__} : sans forme JSON native")
        if isinstance(node, dict):
            for key in node:
                assert type(key) is str, f"{path} : clé {key!r} non chaîne"
        if type(node) is float:
            assert node == node and node not in (
                float("inf"), float("-inf")), f"{path} : flottant non fini"


def test_the_report_survives_the_json_path_that_actually_publishes_it():
    """LA PREUVE DE PUBLICATION, faite par le vrai chemin.

    Pas de `default=` permissif : un convertisseur de secours ferait passer
    le rapport en transformant silencieusement ce qui n'a pas de forme, et
    la question posée ici est justement de savoir si le rapport EN A UNE.
    """
    sonde = _probe()
    rapport = sonde.report()

    texte = json.dumps(rapport, sort_keys=True, ensure_ascii=False)
    relu = json.loads(texte)

    publie = [pas["intentions"] for pas in relu["scenarios"]]
    canonique = [pas["intentions"] for pas in R.publishable_plan(sonde.plan)]
    assert publie == canonique, "le plan publié n'est pas la projection"
    assert relu["plan_sha256"] == sonde.plan_sha256


def test_the_published_plan_hashes_back_to_the_announced_fingerprint():
    """… et l'empreinte se REFAIT depuis ce qui a été publié.

    Sans ça, `plan_sha256` attesterait un objet que personne ne reçoit : le
    lecteur tiendrait un plan et une empreinte qui ne parlent pas du même
    objet, et il n'aurait aucun moyen de s'en apercevoir.
    """
    sonde = _probe()
    relu = json.loads(json.dumps(sonde.report(), sort_keys=True,
                                 ensure_ascii=False))
    plan = [{cle: valeur for cle, valeur in pas.items() if cle != "status"}
            for pas in relu["scenarios"]]
    refait = hashlib.sha256(
        json.dumps(plan, sort_keys=True, ensure_ascii=False)
        .encode("utf-8")).hexdigest()
    assert refait == sonde.plan_sha256


def test_the_whole_report_carries_only_native_json_types():
    """Récursivement, et jusqu'aux feuilles. Un seul nœud sans forme suffit
    à faire tomber la publication entière — la frontière ne se tient pas
    « en général »."""
    _the_frontier_holds(_probe().report(), "rapport")


def test_the_canonical_projection_is_the_only_one_there_is():
    """UNE PROJECTION, DEUX CONSOMMATEURS. `plan_sha256` et `report()`
    publient le MÊME objet — deux encodages du même fait divergent le jour
    où l'un bouge, et c'est précisément ce qui vient d'arriver."""
    sonde = _probe()
    canonique = R.publishable_plan(sonde.plan)
    _the_frontier_holds(canonique, "projection")
    empreinte = hashlib.sha256(
        json.dumps(canonique, sort_keys=True, ensure_ascii=False)
        .encode("utf-8")).hexdigest()
    assert empreinte == sonde.plan_sha256
    for publie, projete in zip(sonde.report()["scenarios"], canonique):
        assert {c: v for c, v in publie.items() if c != "status"} == projete


def test_the_published_plan_is_a_copy_and_the_internal_one_stays_frozen():
    """LE PLAN INTERNE RESTE IMMUABLE, et ce qui sort est une COPIE.

    Rendre l'objet interne le ferait modifier par son lecteur : le plan
    changerait sans que `plan_sha256` bouge, et l'empreinte attesterait
    alors un objet qui n'existe plus.
    """
    sonde = _probe()
    avant = sonde.plan_sha256
    rapport = sonde.report()

    rapport["scenarios"][0]["intentions"][0]["cloid"] = "0xsaboté"
    rapport["scenarios"][0]["intentions"].append({"role": "intrus"})
    rapport["scenarios"].append({"scenario": "intrus"})

    assert sonde.plan[0]["intentions"][0]["cloid"] != "0xsaboté"
    assert len(sonde.plan[0]["intentions"]) == len(
        R.INTENTIONS[R.SCENARIOS[0]])
    assert sonde.plan_sha256 == avant
    encore = sonde.report()
    assert encore["scenarios"][0]["intentions"][0]["cloid"] != "0xsaboté"
    assert len(encore["scenarios"]) == len(R.SCENARIOS)


def test_the_projection_refuses_what_has_no_json_form():
    """ET ELLE REFUSE PLUTÔT QUE DE CONVERTIR.

    Un `Path`, un `set`, des octets, un `NaN` : chacun a une conversion
    « évidente » et fausse. `str(Path)` publie une arborescence de machine ;
    `list(set)` publie un ordre que personne ne tient ; `NaN` traverse
    `json.dumps` en `NaN`, que la plupart des lecteurs refusent. Convertir
    en silence, c'est publier une chose pour une autre.
    """
    import enum
    from pathlib import Path as Chemin

    class Etiquette(str, enum.Enum):
        """Une valeur qui EST une chaîne et n'en est pas une.

        `isinstance(Etiquette.ROLE, str)` est vrai, et c'est le piège :
        elle franchirait la frontière sous le nom de son type parent, en
        perdant en route ce qui la distinguait. La reconnaissance par type
        EXACT est ce qui l'arrête.
        """

        ROLE = "open"

    for valeur in (Chemin("/tmp/x"), {1, 2}, b"octets", float("nan"),
                   float("inf"), Etiquette.ROLE, object()):
        with pytest.raises(ExecutionRefusal):
            R.publishable_plan([{"scenario": "C1a", "what": "x",
                                 "intentions": [{"role": valeur}]}])


def test_the_projection_refuses_a_field_name_that_is_not_a_name():
    """UNE CLÉ NON CHAÎNE EST LE CAS SOURNOIS, parce que `json.dumps` LA
    LAISSE PASSER : il convertit `1` en `"1"` sans rien dire. Le lecteur
    reçoit alors un champ dont le nom n'a jamais été un nom, et la
    relecture ne rend pas ce qui avait été écrit — un aller-retour qui ne
    referme pas est une publication qui ment sur son contenu."""
    for clef in (1, True, None, (1, 2)):
        with pytest.raises(ExecutionRefusal) as leve:
            R.publishable_plan([{"scenario": "C1a", "what": "x",
                                 "intentions": [{clef: "open"}]}])
        assert "chaînes" in str(leve.value), clef


def test_the_plan_digest_is_pinned_to_the_registered_value():
    """LE PLAN EST GELÉ SUR SON EMPREINTE, ET C'EST CELLE QU'ON A
    PRÉ-ENREGISTRÉE.

    « Elle diffère de celle d'avant » aurait passé pour n'importe quelle
    dérive future, y compris une régression : ce test-là serait vert dès
    le premier commit et muet ensuite. Une empreinte ÉPINGLÉE tombe dans
    les deux sens, et c'est elle que porte la ligne de
    `docs/history/PREREGISTRATIONS.jsonl`. R7 porte l'inscription UNIQUE de cette
    révision et interdit d'en ouvrir une seconde pour la même décision :
    cette livraison s'exécute sous elle, et c'est ici que l'empreinte du
    plan qu'elle décrit est tenue.
    """
    attendu = {
        "testnet":
            "fbcb45ba353e734f0ac74d89925efd5fdddc4c077c776f76e42cadfa58661a61",
        "mainnet":
            "d9e706f7ff7e3952e7cc8f2097b7306cc56f881042944aca32bd679a1ae15776",
    }
    for reseau, empreinte in attendu.items():
        sonde = R.Probe(candidate="M1-C1-V2", network=reseau,
                        account=ACCOUNT, run="r")
        assert sonde.plan_sha256 == empreinte, reseau
