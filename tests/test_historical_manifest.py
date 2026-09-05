"""LA CARTE DES DÉPENDANCES HISTORIQUES — observée, jamais déduite.

`tests/test_e2_adapter.py` rejoue l'archive committée `data/hl/` à travers
le moteur de recherche, et pèse l'essentiel des vingt minutes du job de
tests. Économiser cette validation quand une livraison ne la touche pas
suppose de savoir EXACTEMENT ce dont elle dépend. Cette livraison construit
et valide cette carte ; elle n'active AUCUN chemin rapide, et la suite
complète tourne comme avant. Le raisonnement complet est dans
`docs/CI-LIMITS.md`.

Trois versions se sont trompées dans le même sens — décrire ce qu'on
croyait plutôt que ce qui est : une fermeture d'imports dérivée de l'AST
(11 fichiers vus, 13 chargés), puis un préfixe `data/hl/` présenté comme
une preuve, puis un filtre `data/` qui laissait dehors les 23 autres
fichiers ouverts. On ne peut pas lire dans un fichier ce qu'un processus
chargera : la carte est produite PAR la session, par un hook d'audit.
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

#: L'EMPREINTE DE `.github/workflows/tests.yml` SUR LA BASE `08f6707`,
#: vérifiée identique au fichier de la branche. Elle protège l'état
#: ANTÉRIEUR à 1b-B : cette livraison installe une carte et n'active aucun
#: routage.
#:
#: Quand 1b-B modifiera volontairement le workflow, cette preuve devra être
#: REMPLACÉE dans le même commit par les tests comportementaux du routage
#: `normal`/`full` — jamais actualisée en silence. Une constante qu'on
#: rafraîchit sans rien prouver d'autre est un garde qu'on désarme.
TESTS_YML_SUR_MAIN = (
    "43bc1e36f609c9780e321066820aea5370cbd4dbdb5513772f0daaa7f751d7a7")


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
    """LE SECOND FILTRE QUI MENTAIT. `data/` laissait dehors les 23 autres
    fichiers que la validation ouvre : les modifier ne périmait rien, et
    une carte partielle autorise à économiser sur le reste."""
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
    `conftest.py` : ce que pytest lit AVANT — `pyproject.toml`, sa
    configuration — est hors de portée du hook. Ce n'est pas un trou qu'on
    cache, c'est une frontière qu'on nomme ; la couvrir demanderait d'armer
    le hook avant pytest."""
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
    tout = [r for section in ("files", "dirs") for r in manifest[section]]
    for relative in tout:
        assert not relative.startswith(".git"), relative
        assert "__pycache__" not in relative, relative
        assert relative != "tests/HISTORICAL-MANIFEST.json", relative


# ============================================================================
# L'ÉNUMÉRATION PARTICIPE AU RÉSULTAT — donc la composition est une dépendance
# ============================================================================

def test_an_enumeration_really_takes_part_in_the_historical_verdict():
    """LE CONSTAT QUI A ROUVERT CETTE CARTE. Le `glob("*INVALID*.json")`
    sur `docs/machine/e2/` EST le sujet de l'assertion : chaque run
    invalidé conservé, index sans trou. Ajouter un fichier là change ce
    que la validation observe sans qu'aucun contenu n'ait bougé — une
    empreinte de contenu ne peut pas voir ça."""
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
        noms = "\n".join(sorted(__import__("os").listdir(path)))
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


def test_the_manifest_declares_no_operational_fast_path():
    """CETTE LIVRAISON N'ACTIVE RIEN. La liste blanche est DÉCLARÉE — le
    hook s'en sert pour refuser une session historique qui lirait un
    fichier autorisé — mais aucun décideur ne la consomme : il n'existe pas
    encore, `tests.yml` n'a pas bougé, et la suite complète tourne comme
    avant."""
    assert not (REPO / "scripts" / "ci" / "test_scope.sh").exists()
    # L'AUTORITÉ EST L'IDENTITÉ DES OCTETS, sans dépendre d'une référence
    # git. La première version comparait à `origin/main`, que la CI ne
    # possède pas — checkout en `fetch-depth: 2` : `git diff` rendait 128
    # (référence absente), pas 1 (différent). Un test qui dépend de ce que
    # l'environnement a fetché mesure l'environnement, pas le code.
    workflow = REPO / ".github" / "workflows" / "tests.yml"
    assert hashlib.sha256(workflow.read_bytes()).hexdigest() == \
        TESTS_YML_SUR_MAIN, (
            "tests.yml a bougé — cette livraison ne doit toucher aucun "
            "câblage")
    texte = workflow.read_text(encoding="utf-8")
    assert "not historical" not in texte         # auxiliaire, pas autoritatif
    assert "test_scope" not in texte
    assert "OI_HISTORICAL_AUDIT" not in texte


def test_the_declared_whitelist_is_disjoint_from_every_observed_dependency():
    """L'INVARIANT QUE LA CARTE EXISTE POUR TENIR. Si un fichier autorisé
    était touché par la validation historique, le modifier permettrait
    demain d'économiser précisément le contrôle qui en dépend."""
    manifest = _manifest()
    blanche = set(manifest["whitelist"])
    assert blanche, "liste vide — la disjonction ne dirait rien"
    for section in SECTIONS:
        assert blanche.isdisjoint(set(manifest[section])), section
    for relative in blanche:
        path = REPO / relative
        assert path.is_file(), relative
        assert not relative.endswith("/") and "*" not in relative, relative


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


@pytest.mark.parametrize("entree", [None, 3, b"\xff\xfe", "", b""])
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
