"""LA DÉCISION DE PÉRIMÈTRE — quelle suite ce commit doit-il payer ?

Le job de tests met une vingtaine de minutes, dont l'essentiel dans UNE
validation historique. Ce module décide, et il décide FAIL-CLOSED : la
seule réponse qui ÉCONOMISE est `normal`, et elle exige que TOUT soit
connu. Se tromper vers `full` coûte des minutes ; se tromper vers `normal`
laisse passer du code que personne n'a validé.

LE COMPLÉMENT, PAS UNE LISTE BLANCHE (mandat Vincent 2026-09-13). Ce qui
s'économise est tout ce que la carte observée ne tient pas : une addition
ou une modification hors des empreintes, hors des onze chemins toujours
complets, et qui ne change pas la composition d'une racine de découverte.
La liste blanche de quatre fichiers faisait payer la suite complète à
chaque brief ajouté sous `docs/tranches/` — c'est-à-dire à chaque
livraison. Le raisonnement complet est dans `docs/CI-LIMITS.md`.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCOPE = REPO / "scripts" / "ci" / "test_scope.sh"
MANIFEST = REPO / "tests" / "HISTORICAL-MANIFEST.json"

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@l",
       "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]

#: Des fichiers qui EXISTENT et que la validation historique N'OBSERVE PAS.
#: Les modifier est précisément ce que le complément doit économiser.
NON_OBSERVES = ("docs/PILOTAGE.md", "docs/CI-LIMITS.md", "README.md")

#: Un module de production RÉEL, dans un répertoire empreint, que la
#: validation historique ne charge pas. Le modifier ne change ni une
#: empreinte de contenu ni une composition : c'est le cas qui distingue
#: « répertoire empreint » de « tout ce qui est dessous ».
HORS_CLOTURE = "src/openinterests/research/machine/transcript.py"


def _git(repo, *argv):
    done = subprocess.run([*GIT, *argv], cwd=str(repo),
                          capture_output=True, text=True)
    assert done.returncode == 0, (argv, done.stderr)
    return done.stdout.strip()


def _manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _write(repo, relative, body="x\n"):
    target = Path(repo) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(body, encoding="utf-8")


def _touch(repo, relative):
    """Un octet de plus si le fichier existe, sa création sinon. Ajouter
    plutôt que remplacer : `test_scope.sh` est lui-même exécuté depuis la
    scène, et le remplacer par du texte le rendrait muet. Un JSON ne prend
    qu'un saut de ligne : un commentaire le rendrait illisible, et c'est le
    garde du manifeste qui refuserait à la place de celui qu'on vise."""
    target = Path(repo) / relative
    if target.is_file():
        octets = b"\n" if target.suffix == ".json" else b"\n# un octet de plus\n"
        target.write_bytes(target.read_bytes() + octets)
    else:
        _write(repo, relative)


def _stage(tmp_path, name="depot"):
    """Un dépôt avec le manifeste, les chemins toujours complets et la
    clôture historique RÉELS — copiés du dépôt, jamais réinventés."""
    repo = tmp_path / name
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    manifest = _manifest()
    (repo / "tests").mkdir(parents=True, exist_ok=True)
    (repo / "tests" / "HISTORICAL-MANIFEST.json").write_text(
        MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")
    (repo / "scripts" / "ci").mkdir(parents=True, exist_ok=True)
    (repo / "scripts" / "ci" / "test_scope.sh").write_text(
        SCOPE.read_text(encoding="utf-8"), encoding="utf-8")
    # `uv.lock` est dans l'ensemble sans exister sur `main` : on ne recopie
    # que ce qui existe, et son AJOUT est une scène à part entière.
    presents = [r for r in manifest["always_full"] if (REPO / r).is_file()]
    for relative in presents + list(NON_OBSERVES) \
            + list(manifest["historical"]) + list(manifest["anchors"]) \
            + list(manifest["closure"]) + list(manifest["files"]):
        source = REPO / relative
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    # LES RÉPERTOIRES ÉNUMÉRÉS aussi : le décideur vérifie la composition
    # de ceux de `dirs`, et juge les additions dans ceux de
    # `mechanical_dirs` contre ce qui EXISTE dans la base. Une scène qui ne
    # les recopie pas ferait passer « répertoire absent » ou « entrée
    # neuve » pour la propriété qu'on croit mesurer.
    for relative in list(manifest["dirs"]) + list(manifest["mechanical_dirs"]):
        (repo / relative).mkdir(parents=True, exist_ok=True)
        for nom in sorted((REPO / relative).iterdir()):
            cible = repo / relative / nom.name
            if nom.is_file() and not cible.exists():
                cible.write_bytes(nom.read_bytes())
            elif nom.is_dir():
                cible.mkdir(exist_ok=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    return repo


def _decide(repo, extra=None):
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
           "HOME": str(repo)}
    env.update(extra or {})
    return subprocess.run(["bash", str(repo / "scripts/ci/test_scope.sh")],
                          cwd=str(repo), capture_output=True, text=True,
                          env=env)


def _says(repo, expected, extra=None, raison=None):
    """La décision, et quand on la connaît, LA RAISON. Sans elle, une scène
    qui rend `full` pour une autre cause que celle qu'elle vise — une carte
    périmée par accident — passerait pour la preuve de son garde."""
    done = _decide(repo, extra)
    assert done.returncode == 0, done.stderr
    assert done.stdout == f"scope={expected}\n", (done.stdout, done.stderr)
    if raison is not None:
        assert raison in done.stderr, (raison, done.stderr)


def _commit(repo, message):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", message)


# ============================================================================
# CE QUI S'ÉCONOMISE — le complément de la carte
# ============================================================================

def test_a_framing_brief_added_alone_runs_the_normal_suite(tmp_path):
    """LA PREUVE DU MANDAT. Chaque livraison ajoute un brief sous
    `docs/tranches/` ; avec la liste blanche, ce seul ajout payait la
    validation historique."""
    repo = _stage(tmp_path)
    _write(repo, "docs/tranches/2026-09-13-un-brief.md", "---\n")
    _commit(repo, "un brief")
    _says(repo, "normal")


def test_additions_and_edits_outside_the_map_run_the_normal_suite(tmp_path):
    """Des documents modifiés, un brief ajouté, un module de production
    modifié HORS de la clôture observée : rien de ce que la validation
    historique lit n'a bougé."""
    assert HORS_CLOTURE not in _manifest()["closure"], HORS_CLOTURE
    repo = _stage(tmp_path)
    assert (repo / HORS_CLOTURE).is_file(), "la scène ne modifie rien"
    for relative in NON_OBSERVES + (HORS_CLOTURE,):
        _touch(repo, relative)
    _write(repo, "docs/tranches/2026-09-13-un-brief.md", "---\n")
    _commit(repo, "documents, un brief, un module hors clôture")
    _says(repo, "normal")


def test_adding_a_test_module_runs_the_normal_suite(tmp_path):
    """(a) ARBITRAGE A, 2026-09-15. Dix livraisons sur quatorze payaient la
    validation historique pour UNE raison : un module de test ajouté changeait
    l'empreinte de composition de `tests`. `tests` est désormais NOMMÉ comme
    énuméré par la collecte, et l'addition d'un module se juge ici."""
    assert "tests" in _manifest()["mechanical_dirs"]
    repo = _stage(tmp_path)
    _write(repo, "tests/test_neuf.py", "def test_neuf():\n    assert True\n")
    _commit(repo, "un module de test neuf")
    _says(repo, "normal")


def test_adding_a_module_to_a_closure_package_runs_the_normal_suite(tmp_path):
    """(b) Un module neuf dans un paquet où l'import énumère : la session ne
    le charge que si un module de la clôture l'importe par son nom — donc en
    changeant, donc en payant `full`."""
    chemin = "src/openinterests/research/machine/module_neuf.py"
    assert "src/openinterests/research/machine" in _manifest()["mechanical_dirs"]
    repo = _stage(tmp_path)
    _write(repo, chemin, "VALEUR = 1\n")
    _commit(repo, "un module neuf dans un paquet de la clôture")
    _says(repo, "normal")


# ============================================================================
# TOUTE AMBIGUÏTÉ REND `full` — les visages d'une seule propriété
# ============================================================================
#
# Ces scènes partagent RÉELLEMENT le même oracle : `scope=full`. Chacune
# porte sa raison EN CLAIR, et le fragment attendu sur stderr quand un seul
# garde peut refuser : une scène qui ne produit pas ce qu'elle annonce
# échoue, plutôt que de satisfaire l'assertion par accident.

def _toujours(chemin):
    def scene(repo):
        _touch(repo, chemin)
        _commit(repo, f"{chemin} bouge")
    return scene


def _ajout(chemin):
    def scene(repo):
        assert not (Path(repo) / chemin).exists(), chemin
        _write(repo, chemin, "à venir\n")
        _commit(repo, f"{chemin} apparaît")
    return scene


def _renommage(repo):
    _git(repo, "mv", NON_OBSERVES[0], NON_OBSERVES[0] + ".renomme")
    _git(repo, "commit", "-qm", "renommage")


def _suppression(repo):
    _git(repo, "rm", "-q", NON_OBSERVES[2])
    _git(repo, "commit", "-qm", "suppression")


def _changement_de_type(repo):
    cible = Path(repo) / NON_OBSERVES[0]
    cible.unlink()
    cible.symlink_to(Path(NON_OBSERVES[1]).name)
    _commit(repo, "changement de type")
    statut = _git(repo, "diff", "--no-renames", "--name-status",
                  "HEAD~1", "HEAD").split()[0]
    assert statut == "T", f"la scène ne produit pas un typechange : {statut}"
    assert cible.is_file(), (
        "la scène est fausse : le manifeste refuserait avant le garde de "
        "statut, et le test ne mesurerait pas ce qu'il annonce")


def _base_absente(repo):
    _touch(repo, NON_OBSERVES[0])
    _commit(repo, "un document")
    _git(repo, "update-ref", "-d", "refs/remotes/origin/main")


def _hors_depot(repo):
    ailleurs = Path(repo).parent / "nulle-part"
    (ailleurs / "scripts" / "ci").mkdir(parents=True)
    (ailleurs / "scripts" / "ci" / "test_scope.sh").write_text(
        SCOPE.read_text(encoding="utf-8"), encoding="utf-8")
    return ailleurs


def _manifeste_perime(repo):
    cible = list(_manifest()["closure"])[0]
    _write(repo, cible, (Path(repo) / cible).read_text(encoding="utf-8")
           + "\n# un octet de plus\n")
    _git(repo, "commit", "-qam", "la clôture bouge")


def _manifeste_incomplet(repo):
    _git(repo, "rm", "-q", list(_manifest()["closure"])[0])
    _git(repo, "commit", "-qm", "un module de la clôture disparaît")


def _manifeste_illisible(repo):
    (Path(repo) / "tests" / "HISTORICAL-MANIFEST.json").write_text(
        "{ pas du json", encoding="utf-8")
    _git(repo, "commit", "-qam", "manifeste illisible")


def _empreinte(section):
    def scene(repo):
        cible = Path(repo) / list(_manifest()[section])[0]
        cible.write_bytes(cible.read_bytes() + b"\n")
        _git(repo, "commit", "-qam", f"un octet de plus dans {section}")
    return scene


PERIME = "manifeste illisible ou périmé"
RACINE = "racine de découverte"
MECANIQUE = "n'est pas un module .py"
SOUS_REPERTOIRE = "sous-répertoire neuf"

POURQUOI_FULL = (
    ("renommage", _renommage, "statut D",
     "la destination n'a jamais été jugée, l'origine a disparu"),
    ("suppression", _suppression, "statut D",
     "retiré : une absence peut être ce qu'on lit"),
    ("changement-de-type", _changement_de_type, "statut T",
     "ISOLE LE GARDE DE STATUT : seul lui peut refuser ici"),
    ("diff-vide", lambda repo: None, "diff vide",
     "ne rien voir n'est pas un constat"),
    ("base-de-fusion-absente", _base_absente, "aucune base",
     "sans base, pas de décision"),
    ("hors-depot", _hors_depot, None, "hors dépôt, la même règle"),
    ("manifeste-perime", _manifeste_perime, PERIME,
     "carte périmée qui se croit juste"),
    ("manifeste-incomplet", _manifeste_incomplet, PERIME,
     "territoire disparu"),
    ("manifeste-illisible", _manifeste_illisible, PERIME,
     "illisible ≠ inchangé"),
    ("empreinte-files", _empreinte("files"), PERIME,
     "un préfixe ne l'aurait pas vu"),
    ("empreinte-anchors", _empreinte("anchors"), PERIME,
     "hook ou générateur affaibli"),
    ("empreinte-closure", _empreinte("closure"), PERIME,
     "un module réellement chargé"),
    ("empreinte-historical", _empreinte("historical"), PERIME,
     "le module lui-même"),
    # LES RÉPERTOIRES ÉNUMÉRÉS PAR UN TEST restent tenus par leur composition.
    ("ajout-dans-docs-machine-e2",
     _ajout("docs/machine/e2/STRESS-REPORT-H9-INVALID-1.json"), PERIME,
     "le glob des runs invalidés en verrait un de plus"),
    # LES RÉPERTOIRES ÉNUMÉRÉS PAR L'IMPORT OU LA COLLECTE (arbitrage A,
    # 2026-09-15) : seul un module `.py` qui n'est pas un `conftest.py` s'y
    # ajoute sans payer. Scènes JUMELLES de (a) et (b) : sans elles, un
    # décideur qui ne lit plus rien passerait pour leur preuve.
    ("ajout-pytest-ini-dans-tests", _ajout("tests/pytest.ini"), MECANIQUE,
     "pytest.ini sous tests l'emporterait sur pyproject.toml"),
    ("ajout-conftest-sous-tests", _ajout("tests/x/conftest.py"),
     SOUS_REPERTOIRE, "un conftest dans un sous-répertoire neuf de tests"),
    ("ajout-conftest-dans-un-paquet-de-la-cloture",
     _ajout("src/openinterests/research/machine/conftest.py"),
     "ajoute un conftest.py", "un conftest posé là où l'import énumère"),
    # CONSTAT QA DU 2026-09-15 (run `34972571666`) : le garde lisait le nom
    # du FICHIER FINAL, pas celui de l'entrée qui change la composition. Un
    # sous-répertoire neuf rendait `normal`.
    ("ajout-module-dans-un-sous-repertoire-neuf-de-tests",
     _ajout("tests/nouveau/test_x.py"), SOUS_REPERTOIRE,
     "un .py, mais dans un répertoire neuf là où la collecte énumère"),
    ("paquet-neuf-masquant-un-module-de-la-cloture",
     _ajout("src/openinterests/research/exp1/data/__init__.py"),
     SOUS_REPERTOIRE,
     "le chargeur préfère le paquet data/ au module data.py de la clôture"),
    ("ajout-non-py-dans-un-paquet-de-la-cloture",
     _ajout("src/openinterests/research/machine/donnee.json"), MECANIQUE,
     "un fichier qui n'est pas un module, là où l'import énumère"),
    # LES RACINES DE DÉCOUVERTE : ce que la carte ne peut pas voir. Une
    # entrée NEUVE directement à la racine du dépôt (`python -m` y met le
    # répertoire courant) ou sous `src` (`pythonpath`) change ce que la
    # session découvre — configuration de pytest, module homonyme d'une
    # dépendance — sans qu'aucune empreinte ne bouge.
    ("racine-conftest", _ajout("conftest.py"), RACINE,
     "pytest chargerait ce conftest pour la session historique"),
    ("racine-pytest-ini", _ajout("pytest.ini"), RACINE,
     "pytest.ini l'emporte sur pyproject.toml"),
    ("racine-sitecustomize", _ajout("sitecustomize.py"), RACINE,
     "importé au démarrage de l'interpréteur"),
    ("racine-paquet-homonyme", _ajout("numpy/__init__.py"), RACINE,
     "un paquet neuf, pas seulement un fichier, masquerait une dépendance"),
    ("src-module-homonyme", _ajout("src/numpy.py"), RACINE,
     "pythonpath place src avant les dépendances installées"),
    ("src-paquet-homonyme", _ajout("src/yaml/__init__.py"), RACINE,
     "idem, sous forme de paquet"),
    ("chemin-cite-par-git", _ajout("docs/tranches/brief-é.md"),
     "cité par git",
     "un chemin entre guillemets ne se compare pas à ce qu'il nomme"),
)


@pytest.mark.parametrize("scene,raison,pourquoi",
                         [(s, r, p) for _i, s, r, p in POURQUOI_FULL],
                         ids=[i for i, _s, _r, _p in POURQUOI_FULL])
def test_every_ambiguity_pays_the_full_suite(tmp_path, scene, raison,
                                             pourquoi):
    """La propriété est UNE : le moindre doute rend `full`."""
    repo = _stage(tmp_path)
    _says(scene(repo) or repo, "full", raison=raison)


#: Les chemins que la carte n'empreint pas : pour eux, SEUL le garde des
#: chemins toujours complets peut refuser, et la raison le dit. Les deux
#: ancres, elles, sont tenues deux fois — par leur empreinte d'abord.
def _empreint(chemin) -> bool:
    manifest = _manifest()
    return any(chemin in manifest[s]
               for s in ("historical", "anchors", "closure", "files"))


@pytest.mark.parametrize("chemin", _manifest()["always_full"])
def test_every_always_full_path_pays_the_full_suite(tmp_path, chemin):
    """Modifié, ou ajouté s'il n'existe pas (`uv.lock`) : `full`, et pour
    les chemins non empreints, parce qu'ils sont toujours complets."""
    repo = _stage(tmp_path)
    _toujours(chemin)(repo)
    _says(repo, "full",
          raison=PERIME if _empreint(chemin) else "toujours complet")


def test_pyproject_is_always_full_even_against_the_switch(tmp_path):
    """LE CRITÈRE HÉRITÉ DE 1b-A, ET IL EST STRUCTUREL.

    Le hook d'observation démarre à l'import de `conftest.py` : pytest lit
    `pyproject.toml` AVANT, donc le fichier n'entre jamais dans la carte.
    Une dépendance qu'on ne sait pas observer n'est jamais dans le
    complément — le complément est fait de ce qu'on SAIT ne pas lire.
    """
    assert "pyproject.toml" in _manifest()["always_full"]
    assert "pyproject.toml" not in _manifest()["files"]
    repo = _stage(tmp_path)
    _toujours("pyproject.toml")(repo)
    _says(repo, "full", raison="toujours complet")
    _says(repo, "full", extra={"TEST_SCOPE_FORCE": "normal"})


def test_an_edit_at_a_discovery_root_is_not_an_addition(tmp_path):
    """LA RÈGLE DES RACINES NE S'ÉLARGIT PAS. Ce qu'une racine fait
    découvrir dépend de sa COMPOSITION : modifier `README.md` n'y ajoute
    rien, et ne doit rien coûter. Une règle « tout ce qui est à la racine »
    ferait payer la suite complète pour une faute de frappe."""
    repo = _stage(tmp_path)
    _touch(repo, "README.md")
    _commit(repo, "README")
    _says(repo, "normal")


# ============================================================================
# AUCUNE VALEUR NE FORCE `normal`
# ============================================================================

def test_the_force_switch_can_only_ask_for_more(tmp_path):
    """`TEST_SCOPE_FORCE=full` force la suite complète."""
    repo = _stage(tmp_path)
    for relative in NON_OBSERVES:
        _touch(repo, relative)
    _commit(repo, "documents")
    _says(repo, "normal")
    _says(repo, "full", extra={"TEST_SCOPE_FORCE": "full"})
    _says(repo, "normal", extra={"TEST_SCOPE_FORCE": "normal"})


#: Les scènes qui DOIVENT rendre `full`, croisées avec les valeurs qu'un
#: appelant pourrait poser pour l'éviter. Le test précédent n'essayait
#: `normal` que sur un diff DÉJÀ `normal` — un no-op. Le cas qui compte est
#: l'inverse. Mesuré : une mutation honorant `normal` survivait aux 23 tests.
FORCE_SCENES = (("toujours-complet", _toujours(".github/workflows/tests.yml")),
                ("manifeste-perime", _manifeste_perime),
                ("renommage", _renommage),
                ("racine-de-decouverte", _ajout("conftest.py")))
FORCE_VALEURS = ("normal", "NORMAL", "1")


@pytest.mark.parametrize("valeur", FORCE_VALEURS)
@pytest.mark.parametrize("scene", [s for _i, s in FORCE_SCENES],
                         ids=[i for i, _s in FORCE_SCENES])
def test_no_value_of_the_switch_can_ever_force_the_normal_suite(
        tmp_path, scene, valeur):
    """Si le script honorait `normal`, la suite resterait verte pendant
    qu'une livraison touchant le moteur sauterait la validation
    historique."""
    repo = _stage(tmp_path)
    scene(repo)
    _says(repo, "full")
    _says(repo, "full", extra={"TEST_SCOPE_FORCE": valeur})

# LA CARTE ELLE-MÊME — empreintes, existence des entrées, les onze chemins
# écrits en toutes lettres — est prouvée par
# `tests/test_historical_manifest.py`, livré avec elle. La redire ici
# ferait deux surfaces pour une vérité, et c'est le défaut que ce lot passe
# son temps à fermer.


# ============================================================================
# LA PARTITION NE PERD RIEN — et cette preuve avait disparu
# ============================================================================
#
# Elle existait, et je l'ai SUPPRIMÉE en retirant une section voisine qui,
# elle, était bien un doublon. Le résultat : la CI a livré un `full` dont
# personne ne vérifiait qu'il couvrait toute la suite, et mon rapport a pu
# annoncer 2541 tests là où l'arbre committé en portait 2534 sans que rien
# ne rougisse. Une preuve retirée ne se voit pas — c'est ce qui la rend
# coûteuse.
#
# Séparer une suite en deux invocations est une occasion de PERDRE des
# tests : un module que ni l'une ni l'autre ne collecte disparaît en
# silence, et la suite reste verte. Ces tests comparent les populations
# NOMMÉMENT, jamais par leur nombre — un compte égal peut cacher un échange.

def _collected(*extra, cible=("tests",)) -> set:
    # `sys.executable`, JAMAIS `python` : le nom dépend du `PATH` de
    # l'appelant, et un test qui dépend du PATH mesure l'environnement.
    done = subprocess.run(
        [sys.executable, "-m", "pytest", *cible, "--collect-only", "-q",
         "-p", "no:cacheprovider", *extra],
        cwd=str(REPO), capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    return {ligne.strip() for ligne in done.stdout.splitlines()
            if "::" in ligne and not ligne.startswith(" ")}


@pytest.fixture(scope="module")
def populations():
    """Les trois ensembles, mesurés sur L'ARBRE RÉEL — c'est le seul dont
    la CI répond."""
    cibles = tuple(_manifest()["historical"])
    return (_collected(), _collected("-m", "not historical"),
            _collected("-m", "historical", cible=cibles))


def test_the_two_invocations_cover_the_reference_population(populations):
    """SANS PERTE. Leur union est exactement la suite complète : aucun test
    ne tombe entre les deux invocations."""
    reference, normale, historique = populations
    assert reference, "population de référence vide — la mesure ne dit rien"
    assert normale | historique == reference, {
        "perdus": sorted(reference - (normale | historique)),
        "inventés": sorted((normale | historique) - reference)}


def test_no_test_is_executed_twice(populations):
    """SANS DOUBLON. `pytest tests` puis `pytest -m historical` exécuterait
    la validation historique DEUX fois — la première l'inclut déjà."""
    _reference, normale, historique = populations
    assert normale.isdisjoint(historique), sorted(normale & historique)


def test_the_normal_selection_excludes_exactly_the_historical_modules(
        populations):
    """Et la frontière est celle du manifeste : les tests écartés du mode
    normal sont exactement ceux des modules déclarés — ni un de plus, ni un
    de moins. C'est ce qui rend sûr de CIBLER la collecte historique."""
    reference, normale, _historique = populations
    declares = set(_manifest()["historical"])
    ecartes = {node.split("::")[0] for node in reference - normale}
    assert ecartes == declares, {"écartés": sorted(ecartes),
                                 "déclarés": sorted(declares)}


def test_the_historical_selection_holds_only_the_declared_modules(
        populations):
    """La réciproque : rien d'autre n'est entré dans l'invocation
    historique."""
    _reference, _normale, historique = populations
    assert {node.split("::")[0] for node in historique} \
        == set(_manifest()["historical"])
