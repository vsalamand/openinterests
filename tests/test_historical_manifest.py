"""LA CARTE DES DÉPENDANCES HISTORIQUES — observée, jamais déduite.

`tests/test_e2_adapter.py` rejoue l'archive committée à travers le moteur
et pèse l'essentiel des vingt minutes du job. Économiser cette validation
suppose de savoir EXACTEMENT ce dont elle dépend. Cette livraison construit
la carte et n'active AUCUN chemin rapide ; le raisonnement complet est dans
`docs/CI-LIMITS.md`.

Trois versions se sont trompées dans le même sens — décrire ce qu'on
croyait plutôt que ce qui est : une clôture dérivée de l'AST (11 vus, 13
chargés), un préfixe `data/hl/` présenté comme une preuve, puis un filtre
`data/` qui laissait dehors les 20 autres fichiers ouverts. On ne peut pas
lire dans un fichier ce qu'un processus chargera.

Ce que le hook a le droit d'ÉCRIRE est l'autre question, et elle a son
fichier : `tests/test_historical_manifest_writes.py`.
"""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "tests" / "HISTORICAL-MANIFEST.json"
GENERATOR = REPO / "scripts" / "ci" / "historical_manifest.py"

#: Le hook est chargé PAR SON CHEMIN. `conftest` n'est pas un module
#: importable comme un autre — pytest le charge lui-même —, et un
#: `import conftest` marcherait ici et pas ailleurs selon le répertoire de
#: lancement. Un test qui dépend du répertoire courant mesure
#: l'environnement, pas le code.
_spec = importlib.util.spec_from_file_location(
    "oi_conftest_sous_test", REPO / "tests" / "conftest.py")
HOOK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(HOOK)

#: Les sections dont les entrées sont des FICHIERS empreints par leur
#: contenu. `dirs` en est absent : ses empreintes portent sur la
#: COMPOSITION d'un répertoire, pas sur un contenu.
SECTIONS = ("historical", "anchors", "closure", "files")

def _manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ============================================================================
# LE MANIFESTE DÉCRIT L'ARBRE QU'IL PRÉTEND DÉCRIRE
# ============================================================================

@pytest.mark.parametrize("section", SECTIONS)
def test_every_entry_of_the_manifest_carries_the_digest_it_claims(section):
    """La péremption doit être CONSTATABLE : un octet qui bouge sans
    régénération se voit."""
    entrees = _manifest()[section]
    assert entrees, f"section {section} vide — la carte ne décrit rien"
    for relative, digest in entrees.items():
        path = REPO / relative
        assert path.is_file(), (section, relative)
        assert _digest(path) == digest, (section, relative)


def test_the_historical_module_is_the_one_the_marker_names():
    """Le manifeste et le marqueur du fichier doivent s'accorder : une
    carte qui nomme un module non sélectionné décrit une validation qui
    n'a pas lieu."""
    declares = set(_manifest()["historical"])
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "--collect-only", "-q",
         "-p", "no:cacheprovider", "-m", "historical"],
        cwd=str(REPO), capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-2000:]
    selectionnes = {ligne.split("::")[0] for ligne in done.stdout.splitlines()
                    if "::" in ligne}
    assert selectionnes == declares, {"sélectionnés": sorted(selectionnes),
                                      "déclarés": sorted(declares)}


def test_the_anchors_are_the_hook_and_its_generator():
    """Sans eux, on affaiblit l'observation sans qu'une empreinte ne
    bouge."""
    assert set(_manifest()["anchors"]) == set(HOOK.ANCHORS)
    assert set(HOOK.ANCHORS) == {"tests/conftest.py",
                                 "scripts/ci/historical_manifest.py"}


def test_the_observed_closure_holds_production_modules_only():
    """Des modules de production, et rien d'autre."""
    for relative in _manifest()["closure"]:
        assert relative.startswith("src/"), relative


def test_no_declared_prefix_is_presented_as_a_proof():
    """Un préfixe ne dit pas quels fichiers ont été lus, et il ne bouge
    pas quand leur contenu change."""
    assert "reads" not in _manifest(), (
        "un préfixe déclaré ne se présente pas comme une empreinte")


def test_the_map_holds_every_repository_file_touched_not_only_the_archive():
    """LE SECOND FILTRE QUI MENTAIT. `data/` laissait dehors les 20 autres
    fichiers ouverts : une carte partielle autorise à économiser sur le
    reste."""
    fichiers = set(_manifest()["files"])
    assert {f for f in fichiers if f.startswith("data/hl/")}, "archive absente"
    for attendu in ("docs/PREREGISTRATIONS.jsonl",
                    "docs/machine/MACHINE-FACTS.jsonl",
                    "docs/machine/REGISTRY.jsonl",
                    "docs/v5/FREEZE.json",
                    "docs/machine/e2/STRESS-REPORT-H1.json"):
        assert attendu in fichiers, (attendu, sorted(fichiers))
    assert len(fichiers) >= 20, len(fichiers)


def test_what_the_hook_cannot_see_is_named_rather_than_ignored():
    """UNE LIMITE, ÉCRITE. L'observation commence à l'import de
    `conftest.py` : ce que pytest lit AVANT est hors de portée. Une
    frontière qu'on nomme, pas un trou qu'on cache."""
    assert "pyproject.toml" not in _manifest()["files"]
    source = (REPO / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert "sys.addaudithook" in source


def test_no_file_is_counted_twice_across_the_sections():
    """Deux empreintes du même fichier, ce sont deux endroits où les
    faire diverger."""
    manifest = _manifest()
    vus = [r for section in SECTIONS for r in manifest[section]]
    assert len(vus) == len(set(vus)), sorted(
        r for r in vus if vus.count(r) > 1)


def test_the_noise_of_git_and_caches_never_enters_the_map():
    """La mécanique de git, les caches, et la carte elle-même ne sont pas
    des dépendances."""
    manifest = _manifest()
    tout = [r for section in ("files", "dirs", "mechanical_dirs")
            for r in manifest[section]]
    for relative in tout:
        assert not relative.startswith(".git"), relative
        assert "__pycache__" not in relative, relative
        assert relative != "tests/HISTORICAL-MANIFEST.json", relative


# ============================================================================
# L'ÉNUMÉRATION PARTICIPE AU RÉSULTAT — donc la composition est une dépendance
# ============================================================================

def test_an_enumeration_really_takes_part_in_the_historical_verdict():
    """LE CONSTAT QUI A ROUVERT CETTE CARTE. Le `glob("*INVALID*.json")`
    EST le sujet de l'assertion : ajouter un fichier là change ce que la
    validation observe sans qu'aucun contenu n'ait bougé."""
    source = (REPO / "tests" / "test_e2_adapter.py").read_text(
        encoding="utf-8")
    assert 'glob("*INVALID*.json")' in source
    assert "docs" in source and "e2" in source
    assert "docs/machine/e2" in _manifest()["dirs"]


def test_the_composition_of_an_enumerated_directory_is_fingerprinted():
    """L'empreinte est celle de la liste triée des noms."""
    manifest = _manifest()
    assert manifest["dirs"], "aucun répertoire énuméré — la carte est muette"
    for relative, digest in manifest["dirs"].items():
        path = REPO / relative
        assert path.is_dir(), relative
        bruit = set(manifest["dir_noise"])
        noms = "\n".join(sorted(n for n in __import__("os").listdir(path)
                                if n not in bruit))
        attendu = hashlib.sha256(noms.encode("utf-8")).hexdigest()
        assert digest == attendu, relative


def test_adding_a_file_to_an_enumerated_directory_changes_the_map(tmp_path):
    """LE TEST DISCRIMINANT. Un fichier de plus change l'empreinte de
    composition, donc périme la carte."""
    faux = tmp_path / "un-repertoire"
    faux.mkdir()
    (faux / "a.json").write_text("{}", encoding="utf-8")
    avant = HOOK.observed_dirs({HOOK.normalise(str(faux))})
    (faux / "b.json").write_text("{}", encoding="utf-8")
    apres = HOOK.observed_dirs({HOOK.normalise(str(faux))})
    # Hors dépôt, la carte reste vide des deux côtés : c'est la preuve que
    # le filtre « dans le dépôt » tient aussi.
    assert avant == apres == {}
    reel = "docs/machine/e2"
    empreinte = HOOK.observed_dirs({HOOK.normalise(str(REPO / reel))})
    assert list(empreinte) == [reel]
    noms = sorted(__import__("os").listdir(REPO / reel))
    modifie = hashlib.sha256(
        "\n".join(noms + ["STRESS-REPORT-H9-INVALID-1.json"]).encode("utf-8")
    ).hexdigest()
    assert empreinte[reel] != modifie, (
        "un fichier de plus ne change pas l'empreinte de composition")


def test_the_routing_is_now_wired_and_the_transient_pin_is_gone():
    """L'EMPREINTE TRANSITOIRE A ÉTÉ REMPLACÉE, PAS ACTUALISÉE.

    1b-A épinglait le SHA-256 de `tests.yml` pour prouver qu'aucun routage
    n'existait encore. Cette constante portait sa propre règle de
    succession : quand le routage arriverait, la preuve devrait être
    REMPLACÉE dans le même commit par des tests comportementaux — jamais
    rafraîchie en silence, parce qu'une constante qu'on met à jour sans
    rien prouver d'autre est un garde qu'on désarme en le laissant vert.

    Voici le remplacement : le décideur existe, le workflow l'appelle, et
    ce que le routage FAIT est éprouvé par
    `tests/test_ci_topology.py` — invocations, sélection, codes de sortie —
    et par `tests/test_test_scope.py` pour la décision elle-même.
    """
    assert (REPO / "scripts" / "ci" / "test_scope.sh").is_file()
    # La DÉFINITION, pas le texte : chercher la chaîne dans la source
    # trouvait cette ligne-ci, et le test se contredisait lui-même.
    assert "TESTS_YML_SUR_MAIN" not in globals(), (
        "l'empreinte transitoire est encore définie : elle devait être "
        "remplacée par les tests comportementaux, pas conservée")
    workflow = (REPO / ".github" / "workflows" / "tests.yml").read_text(
        encoding="utf-8")
    assert "test_scope.sh" in workflow
    assert 'not historical' in workflow and "-m historical" in workflow


#: LES ONZE, EN TOUTES LETTRES (mandat Vincent 2026-09-13). Le générateur
#: les déclare, le manifeste les porte, le décideur les relit ; cette copie
#: est la troisième surface, et c'est voulu : un chemin qui quitterait
#: l'ensemble dans les deux premières à la fois rendrait `normal` sans
#: qu'aucune empreinte ne bouge. Ici, il fait rougir.
ONZE = (
    "pyproject.toml",
    "uv.lock",
    ".github/workflows/tests.yml",
    "tests/conftest.py",
    "scripts/ci/historical_manifest.py",
    "scripts/ci/test_scope.sh",
    "tests/HISTORICAL-MANIFEST.json",
    "tests/test_test_scope.py",
    "tests/test_historical_manifest.py",
    "tests/test_historical_manifest_writes.py",
    "tests/test_ci_topology.py",
)


def test_the_always_full_set_is_exactly_the_eleven_mandated_paths():
    """Ni un de plus, ni un de moins, et le même des deux côtés. Des
    CHEMINS, jamais un répertoire ni un motif : l'appartenance se compare
    à la ligne exacte du diff."""
    manifest = _manifest()
    assert tuple(manifest["always_full"]) == ONZE
    assert tuple(HOOK._declarations()["always_full"]) == ONZE
    for relative in ONZE:
        assert not relative.endswith("/") and "*" not in relative, relative


def test_an_always_full_path_need_not_exist():
    """`uv.lock` n'existe pas sur `main` (`1caee80`). L'appartenance porte
    sur le chemin : c'est son AJOUT qui changerait la résolution des
    dépendances de la suite, et un ensemble qui exigerait l'existence
    l'aurait retiré — ou aurait rendu la carte illisible, donc `full`
    partout."""
    assert "uv.lock" in _manifest()["always_full"]


def test_the_discovery_roots_are_the_two_sys_path_entries_the_map_cannot_see():
    """La racine du dépôt (`python -m` y met le répertoire courant, et le
    hook la range dans le bruit) et `src` (`pythonpath`, lu avant
    l'armement du hook). `tests` n'en fait pas partie : il est énuméré par la
    collecte, donc NOMMÉ dans la carte, et ses additions sont jugées par le
    décideur."""
    manifest = _manifest()
    assert manifest["discovery_roots"] == [".", "src"]
    assert HOOK._declarations()["discovery_roots"] == [".", "src"]
    assert "src" not in manifest["dirs"] and "." not in manifest["dirs"]
    assert "tests" in manifest["mechanical_dirs"]
    assert "tests" not in manifest["dirs"]
    source = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    assert 'pythonpath = ["src"]' in source


#: CE QUE LA RELECTURE UNIQUE A TROUVÉ, sur la clôture de `main` `1caee80`
#: (mandat 2026-09-13). Une relecture ciblée des tests d'existence du
#: module historique, des treize modules de la clôture et du script qu'il
#: charge — PAS un analyseur, et PAS une preuve d'exhaustivité : une
#: livraison qui ajoute un test d'existence à la clôture modifie un fichier
#: observé, paie `full`, et doit refaire cette relecture.
EXISTENCES_TENUES = (
    # (fichier testé, qui le teste, section qui le tient)
    ("data/hl/funding.jsonl.gz", "exp1/data.py load_funding", "files"),
    ("data/hl/meta.json", "exp1/run.py META, exp1/exp2.py", "files"),
    ("docs/v5/LOOKS.jsonl", "exp1/run.py, exp1/exp2.py", "files"),
    ("docs/machine/e2", "glob INVALID + e2_diagnostics -INVALID-{n}", "dirs"),
)


@pytest.mark.parametrize("chemin,qui,section", EXISTENCES_TENUES,
                         ids=[c for c, _q, _s in EXISTENCES_TENUES])
def test_every_existence_check_of_the_closure_targets_a_held_path(
        chemin, qui, section):
    """Un test d'existence sur un chemin ABSENT serait invisible à la
    carte : `exists()` ne lève aucun événement d'audit, et une ouverture
    ratée n'a pas d'empreinte. Chaque chemin trouvé EXISTE et est tenu —
    par son contenu, ou par la composition du répertoire parcouru."""
    assert chemin in _manifest()[section], (chemin, qui, section)
    assert (REPO / chemin).exists(), (chemin, qui)


# ============================================================================
# LE HOOK — trois événements, une identité par fichier, rien de silencieux
# ============================================================================

def test_the_hook_watches_the_three_events_that_reveal_a_dependency():
    """Une dépendance découverte par `listdir` est une dépendance."""
    assert set(HOOK._WATCHED) == {"open", "os.listdir", "os.scandir"}


def test_the_hook_is_armed_only_by_its_environment_variable():
    """Une variable, pas une inspection des marqueurs : celle-ci
    dépendrait de l'ordre de collecte. Et dans la suite normale, le hook
    n'est pas armé."""
    assert HOOK.ARMED is False
    source = (REPO / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert 'os.environ.get("OI_HISTORICAL_AUDIT")' in source


@pytest.mark.parametrize("ecriture", ["docs/PILOTAGE.md",
                                      "./docs/PILOTAGE.md",
                                      "docs/../docs/PILOTAGE.md"])
def test_every_way_of_writing_a_path_resolves_to_one_identity(ecriture,
                                                              monkeypatch):
    """L'événement rend le chemin tel que l'appelant l'a écrit, et la
    liste blanche était comparée en absolu : une même lecture échappait au
    contrôle selon sa forme."""
    monkeypatch.chdir(REPO)
    attendu = HOOK.normalise(str(REPO / "docs" / "PILOTAGE.md"))
    assert HOOK.normalise(ecriture) == attendu
    assert attendu.endswith("/docs/PILOTAGE.md")


def test_a_warm_bytecode_cache_never_hides_a_source_dependency(tmp_path):
    """CE QUE LE CACHE CACHAIT. Quand le `.pyc` est chaud, Python ouvre le
    cache et JAMAIS la source : la dépendance devenait invisible, et la
    carte dépendait de l'état du cache. Mesuré :
    `scripts/e2_diagnostics.py` absent de la carte écrite ici, observé en
    intégration continue sur un arbre neuf.

    Le hook traduit donc le cache vers sa source — l'observation ne dépend
    plus des conditions du run.
    """
    module = REPO / "scripts" / "e2_diagnostics.py"
    assert module.is_file(), "la mise en scène suppose ce module"
    cache = module.parent / "__pycache__" / "e2_diagnostics.cpython-312.pyc"
    traduit = HOOK.source_plutot_que_cache(str(cache))
    assert traduit == str(module), traduit
    # Et un chemin qui n'est pas un cache traverse sans être touché.
    assert HOOK.source_plutot_que_cache(str(module)) == str(module)


def test_the_map_holds_the_source_a_warm_cache_would_have_hidden():
    """Et la carte le porte : ce module est une dépendance de la validation
    historique, cache chaud ou non."""
    assert "scripts/e2_diagnostics.py" in _manifest()["files"]


def test_a_file_descriptor_is_not_an_unresolved_path():
    """UN DESCRIPTEUR N'EST PAS UN CHEMIN. `open()` accepte un entier —
    rouvrir un descripteur déjà ouvert — et pour l'obtenir il a fallu
    ouvrir le fichier PAR SON NOM plus tôt : ce nom-là, le hook l'a vu.

    Le ranger dans les irrésolus faisait échouer la session sur une lecture
    DÉJÀ observée. Mesuré en intégration continue : `['11']`, là où la
    machine locale ne le produisait pas.
    """
    assert HOOK.est_un_descripteur(11)
    assert HOOK.est_un_descripteur(0)
    # Les booléens sont des entiers en Python, et `True` n'est pas un
    # descripteur plausible : il reste un irrésolu.
    assert not HOOK.est_un_descripteur(True)
    assert not HOOK.est_un_descripteur("11")
    assert not HOOK.est_un_descripteur(None)


@pytest.mark.parametrize("entree", [None, b"\xff\xfe", "", b""])
def test_a_path_that_cannot_be_resolved_is_never_silently_no_read(entree):
    """Ce qu'on ne sait pas interpréter n'est pas une observation vide :
    les irrésolus font échouer la session."""
    assert HOOK.normalise(entree) is None, entree


def test_the_session_fails_when_a_path_could_not_be_resolved():
    """Et le refus est écrit dans le hook, pas espéré."""
    source = (REPO / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert "_UNRESOLVED" in source
    assert "n'est pas une observation vide" in source


def test_the_observed_closure_sees_what_the_static_one_could_not():
    """CE QUE L'AST NE VOYAIT PAS : les deux `__init__.py` de paquet,
    absents de la fermeture statique, présents dans la dynamique."""
    module = importlib.import_module("openinterests.research.exp1.run")
    assert module is not None
    observee = HOOK.observed_closure()
    for paquet in ("src/openinterests/__init__.py",
                   "src/openinterests/research/__init__.py"):
        assert paquet in observee, sorted(observee)[:6]
    for relative, digest in observee.items():
        assert len(digest) == 64 and relative.startswith("src/")


def test_a_file_touched_is_reported_with_its_digest():
    """Y compris découvert par un parcours de répertoire : le hook capte
    les trois événements, et `observed_files` empreint ce qu'il a vu."""
    lu = REPO / "data" / "hl" / "meta.json"
    assert HOOK.observed_files({HOOK.normalise(str(lu))}) == {
        "data/hl/meta.json": _digest(lu)}


def test_nothing_outside_the_repository_enters_the_map():
    """Une lecture de bibliothèque standard ou de site-packages n'est pas
    une dépendance de ce dépôt."""
    assert HOOK.observed_files({HOOK.normalise("/etc/hosts")}) == {}
    assert HOOK.observed_dirs({HOOK.normalise("/etc")}) == {}


def test_a_file_already_anchored_elsewhere_is_not_counted_twice():
    """`deja` porte ce que les autres sections tiennent déjà : deux
    empreintes du même fichier, ce sont deux endroits où les faire
    diverger."""
    lu = REPO / "data" / "hl" / "meta.json"
    vus = {HOOK.normalise(str(lu))}
    assert HOOK.observed_files(vus, deja={"data/hl/meta.json"}) == {}


# ============================================================================
# LE GÉNÉRATEUR — il fait tourner, il ne devine pas
# ============================================================================

def test_the_generator_runs_the_historical_session_to_observe_it():
    """Régénérer coûte une validation historique complète : c'est ce que
    « observé » veut dire."""
    source = GENERATOR.read_text(encoding="utf-8")
    assert "OI_HISTORICAL_AUDIT" in source
    # `assert "-m", "historical" in source` : un TUPLE, donc toujours vrai.
    # Écrit puis relu tout de suite — la classe « assertion qui n'assère
    # rien » que ce dépôt paie en boucle, dans le test qui la traque.
    assert '"-m",' in source and '"historical"' in source
    assert "import ast" not in source, (
        "la clôture ne se déduit plus d'un arbre syntaxique")


def test_the_generator_targets_the_declared_modules_only():
    """Sur toute la suite, pytest importe tout avant de désélectionner :
    `sys.modules` porterait la clôture du PROCESSUS. Mesuré : 103 contre
    13."""
    source = GENERATOR.read_text(encoding="utf-8")
    assert "*HISTORICAL" in source
    assert '"tests"' not in source.split("def _run_historical")[1].split(
        "def ")[0]


def test_the_generator_and_the_hook_agree_on_what_is_historical():
    """Le module déclaré dans le générateur est celui que la carte
    porte."""
    source = GENERATOR.read_text(encoding="utf-8")
    assert 'HISTORICAL = ("tests/test_e2_adapter.py",)' in source
    assert set(_manifest()["historical"]) == {"tests/test_e2_adapter.py"}


# ============================================================================
# LES ÉNUMÉRATIONS MÉCANIQUES — nommées, pas empreintes (arbitrage A, 2026-09-15)
# ============================================================================

def _enumere_depuis(appelant, chemin, monkeypatch):
    """Rejoue un événement d'audit comme si `appelant` avait listé `chemin` :
    le hook lit le nom du module de la trame qui l'appelle."""
    touches, mecaniques = set(), set()
    monkeypatch.setattr(HOOK, "_TOUCHED", touches)
    monkeypatch.setattr(HOOK, "_ENUMERE_PAR_LA_MECANIQUE", mecaniques)
    monkeypatch.setattr(HOOK, "_UNRESOLVED", set())
    exec("_watch('os.listdir', (chemin,))",
         {"__name__": appelant, "_watch": HOOK._watch, "chemin": str(chemin)})
    return touches, mecaniques


@pytest.mark.parametrize("appelant", ["importlib._bootstrap_external",
                                      "_frozen_importlib_external",
                                      "_pytest.pathlib", "_pytest"])
def test_an_import_or_collection_enumeration_is_named_not_compared(
        appelant, monkeypatch):
    """Mesuré sous Python 3.12 pendant la collecte historique : ces appelants
    sont les SEULS à lister `tests` et les quatre paquets de la clôture."""
    touches, mecaniques = _enumere_depuis(appelant, REPO / "tests",
                                          monkeypatch)
    assert touches == set()
    assert mecaniques == {HOOK.normalise(str(REPO / "tests"))}
    assert HOOK.observed_mechanical(mecaniques, touches) == ["tests"]
    assert HOOK.observed_dirs(touches) == {}


@pytest.mark.parametrize("appelant", ["glob", "pathlib",
                                      "tests.test_e2_adapter", "_pytestx",
                                      "importlib.metadata", None])
def test_any_other_enumeration_stays_compared_by_composition(
        appelant, monkeypatch):
    """`docs/machine/e2` est parcouru par un `glob` DU TEST : son résultat
    participe au verdict. Tout appelant qui n'est ni l'import ni la
    collecte — y compris un nom qu'on ne sait pas lire — reste empreint."""
    cible = REPO / "docs" / "machine" / "e2"
    touches, mecaniques = _enumere_depuis(appelant, cible, monkeypatch)
    assert mecaniques == set()
    assert list(HOOK.observed_dirs(touches)) == ["docs/machine/e2"]
    assert HOOK.observed_mechanical(mecaniques, touches) == []


def test_a_directory_enumerated_by_both_stays_compared():
    """Dans le doute, on empreint : une énumération non mécanique suffit."""
    tests = HOOK.normalise(str(REPO / "tests"))
    assert list(HOOK.observed_dirs({tests})) == ["tests"]
    assert HOOK.observed_mechanical({tests}, {tests}) == []


def test_the_closure_imports_nothing_dynamically():
    """LA CONDITION DE L'ARBITRAGE A. Un module ajouté dans un répertoire
    énuméré par l'import n'est lu par la session historique que si la
    clôture l'importe PAR SON NOM. Un import dynamique dans la clôture le
    chargerait sans qu'aucune empreinte ne bouge."""
    for module in _manifest()["closure"]:
        source = (REPO / module).read_text(encoding="utf-8")
        for motif in ("importlib", "__import__", "pkgutil"):
            assert motif not in source, f"{module} : {motif}"


def test_the_mechanical_directories_are_named_and_e2_stays_compared():
    manifest = _manifest()
    assert manifest["mechanical_dirs"] == sorted(manifest["mechanical_dirs"])
    assert set(manifest["mechanical_dirs"]) == {
        "src/openinterests", "src/openinterests/research",
        "src/openinterests/research/exp1",
        "src/openinterests/research/machine", "tests"}
    assert list(manifest["dirs"]) == ["docs/machine/e2"]


def test_the_real_hook_attributes_real_enumerations_in_a_fresh_interpreter():
    """CONSTAT QA DU 2026-09-15 (morceau 2, non bloquant) : l'attribution
    n'était prouvée qu'en rejouant `_watch` depuis une trame FABRIQUÉE. Ici
    le VRAI hook est armé comme en CI — `OI_HISTORICAL_AUDIT=1` à l'import
    de `conftest.py` — dans un interpréteur neuf, et ce sont le VRAI
    chargeur d'import et un VRAI `glob` qui énumèrent."""
    import os
    import subprocess
    import sys
    programme = (
        "import glob, importlib, importlib.util, json, sys\n"
        f"sys.path.insert(0, {str(REPO)!r})\n"
        "spec = importlib.util.spec_from_file_location('oi_hook', "
        f"{str(REPO / 'tests' / 'conftest.py')!r})\n"
        "hook = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(hook)\n"
        "assert hook.ARMED\n"
        "importlib.invalidate_caches()\n"
        "import tests.l4_verrou\n"
        f"glob.glob({str(REPO / 'docs' / 'machine' / 'e2')!r} + '/*INVALID*.json')\n"
        "bruit = ('__pycache__', '.pytest_cache', '.git')\n"
        "print(json.dumps({'mecaniques': hook.observed_mechanical(bruit=bruit),\n"
        "                  'comparees': list(hook.observed_dirs(bruit=bruit))}))\n")
    fait = subprocess.run([sys.executable, "-c", programme], cwd=str(REPO),
                          capture_output=True, text=True, timeout=120,
                          env={**os.environ, "OI_HISTORICAL_AUDIT": "1",
                               "OI_HISTORICAL_MANIFEST_WRITE": ""})
    assert fait.returncode == 0, fait.stderr[-2000:]
    vu = json.loads(fait.stdout.strip().splitlines()[-1])
    assert "tests" in vu["mecaniques"], vu
    assert "tests" not in vu["comparees"], vu
    assert "docs/machine/e2" in vu["comparees"], vu
    assert "docs/machine/e2" not in vu["mecaniques"], vu


def test_a_package_directory_really_shadows_a_module_of_the_same_name(
        tmp_path):
    """LA RAISON DU GARDE « sous-répertoire neuf → full », mesurée : un
    paquet `data/` posé à côté de `data.py` l'emporte à l'import. Une addition
    en `.py` peut donc changer ce que la clôture charge sans qu'aucune de ses
    empreintes ne bouge."""
    import subprocess
    import sys
    paquet = tmp_path / "paquet_temoin"
    (paquet / "data").mkdir(parents=True)
    (paquet / "__init__.py").write_text("", encoding="utf-8")
    (paquet / "data.py").write_text("SOURCE = 'module'\n", encoding="utf-8")
    (paquet / "data" / "__init__.py").write_text("SOURCE = 'paquet'\n",
                                                 encoding="utf-8")
    fait = subprocess.run(
        [sys.executable, "-c",
         "import paquet_temoin.data as d; print(d.SOURCE)"],
        cwd=str(tmp_path), capture_output=True, text=True, timeout=60)
    assert fait.returncode == 0, fait.stderr
    assert fait.stdout.strip() == "paquet"
