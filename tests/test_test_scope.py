"""LA DÉCISION DE PÉRIMÈTRE — quelle suite ce commit doit-il payer ?

Le job de tests met une vingtaine de minutes, dont l'essentiel dans UNE
validation historique. Ce module décide, et il décide FAIL-CLOSED : la
seule réponse qui ÉCONOMISE est `normal`, et elle exige que TOUT soit
connu. Se tromper vers `full` coûte des minutes ; se tromper vers `normal`
laisse passer du code que personne n'a validé.

La liste blanche ne préautorise AUCUN fichier absent : une liste fermée
n'accorde pas aujourd'hui une permission à un contenu que personne n'a lu.
Le raisonnement complet est dans `docs/CI-LIMITS.md`.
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

#: Des fichiers qui n'existent PAS, dans des répertoires ÉNUMÉRÉS par le
#: manifeste. Les y créer change la composition que la validation
#: historique observe, sans qu'aucun contenu n'ait bougé : `full`.
#:
#: LES DEUX PREMIERS ONT CHANGÉ AVEC LA RÈGLE. Ils désignaient
#: `transcript.py` et son test — des fichiers qui EXISTENT depuis, et que
#: la validation historique ne touche jamais. Sous la liste blanche, les
#: modifier payait la suite complète parce qu'ils n'étaient pas dans une
#: liste de quatre entrées ; sous l'ensemble observé, les modifier rend
#: `normal`, et c'est exactement le gain visé. Ce qui doit rester `full`
#: est l'AJOUT dans un répertoire énuméré — c'est ce que ces trois scènes
#: mesurent désormais, et une scène qui mesurait une liste ne mesure pas
#: moins qu'avant : elle mesure la bonne grandeur.
FUTURS = ("src/openinterests/research/machine/inexistant.py",
          "tests/test_inexistant.py",
          "src/openinterests/research/exp1/inexistant.py")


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


def _stage(tmp_path, name="depot"):
    """Un dépôt avec le manifeste, la liste blanche et la clôture
    historique RÉELS — copiés du dépôt, jamais réinventés."""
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
    for relative in list(manifest["whitelist"]) \
            + list(manifest["historical"]) + list(manifest["anchors"]) \
            + list(manifest["closure"]) + list(manifest["files"]):
        source = REPO / relative
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    # LES RÉPERTOIRES ÉNUMÉRÉS aussi : le décideur vérifie leur
    # composition, et une scène qui ne les recopie pas ferait passer
    # « répertoire absent » pour la propriété qu'on croit mesurer.
    for relative in manifest["dirs"]:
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


def _says(repo, expected, extra=None):
    done = _decide(repo, extra)
    assert done.returncode == 0, done.stderr
    assert done.stdout == f"scope={expected}\n", (done.stdout, done.stderr)


# ============================================================================
# LE SEUL CHEMIN QUI ÉCONOMISE
# ============================================================================

def test_a_diff_entirely_inside_the_whitelist_runs_the_normal_suite(tmp_path):
    """La seule réponse qui économise, et elle exige que TOUT soit connu."""
    repo = _stage(tmp_path)
    for relative in _manifest()["whitelist"]:
        _write(repo, relative, "modifié\n")
    _git(repo, "commit", "-qam", "documents")
    _says(repo, "normal")


# ============================================================================
# TOUTE AMBIGUÏTÉ REND `full` — quinze visages d'une seule propriété
# ============================================================================
#
# Ces scènes partagent RÉELLEMENT le même oracle : `scope=full`. Les
# regrouper n'est pas les diluer — c'est dire que la propriété est une, et
# que se tromper vers `full` coûte des minutes quand se tromper vers
# `normal` laisse passer du code que personne n'a validé.
#
# Chaque scène porte sa raison EN CLAIR à côté d'elle, et vérifie sa propre
# mise en scène : une scène qui ne produit pas ce qu'elle annonce échoue
# AVANT l'assertion principale, plutôt que de la satisfaire par accident.

def _hors_liste(repo):
    """Un document ET un ajout dans un répertoire énuméré : la décision est
    une conjonction, et le second suffit à la faire tomber."""
    _write(repo, _manifest()["whitelist"][0], "modifié\n")
    _write(repo, "src/openinterests/quelque_chose.py", "X = 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "un document et un ajout observé")


def _futur(chemin):
    def scene(repo):
        # LA SCÈNE VÉRIFIE SA PROPRE MISE EN SCÈNE : si le fichier existait
        # déjà, ce serait une MODIFICATION, et le test mesurerait autre
        # chose que ce qu'il annonce.
        assert not (Path(repo) / chemin).exists(), chemin
        assert chemin not in _manifest()["whitelist"], chemin
        _write(repo, chemin, "à venir\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "un fichier neuf")
    return scene


def _renommage(repo):
    liste = _manifest()["whitelist"]
    _git(repo, "mv", liste[0], liste[0] + ".renomme")
    _git(repo, "commit", "-qm", "renommage")


def _suppression(repo):
    _git(repo, "rm", "-q", _manifest()["whitelist"][0])
    _git(repo, "commit", "-qm", "suppression")


def _changement_de_type(repo):
    liste = _manifest()["whitelist"]
    cible = Path(repo) / liste[1]
    cible.unlink()
    cible.symlink_to(Path(liste[2]).name)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "changement de type")
    statut = _git(repo, "diff", "--no-renames", "--name-status",
                  "HEAD~1", "HEAD").split()[0]
    assert statut == "T", f"la scène ne produit pas un typechange : {statut}"
    assert cible.is_file(), (
        "la scène est fausse : le manifeste refuserait avant le garde de "
        "statut, et le test ne mesurerait pas ce qu'il annonce")


def _base_absente(repo):
    _write(repo, _manifest()["whitelist"][0], "modifié\n")
    _git(repo, "commit", "-qam", "un document")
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


POURQUOI_FULL = (
    ("un-ajout-observe", _hors_liste, "la décision est une conjonction"),
    ("ajout-dans-machine", _futur(FUTURS[0]), "la composition change"),
    ("ajout-dans-tests", _futur(FUTURS[1]), "idem, côté tests"),
    ("ajout-dans-exp1", _futur(FUTURS[2]), "idem, côté moteur"),
    ("renommage", _renommage, "la destination n'a jamais été jugée"),
    ("suppression", _suppression, "retiré sans que la liste le sache"),
    ("changement-de-type", _changement_de_type,
     "ISOLE LE GARDE DE STATUT : seul lui peut refuser ici"),
    ("diff-vide", lambda repo: None, "ne rien voir n'est pas un constat"),
    ("base-de-fusion-absente", _base_absente, "sans base, pas de décision"),
    ("hors-depot", _hors_depot, "hors dépôt, la même règle"),
    ("manifeste-perime", _manifeste_perime, "carte périmée qui se croit juste"),
    ("manifeste-incomplet", _manifeste_incomplet, "territoire disparu"),
    ("manifeste-illisible", _manifeste_illisible, "illisible ≠ inchangé"),
    ("empreinte-files", _empreinte("files"), "un préfixe ne l'aurait pas vu"),
    ("empreinte-anchors", _empreinte("anchors"), "hook ou générateur affaibli"),
    ("empreinte-closure", _empreinte("closure"), "un module réellement chargé"),
    ("empreinte-historical", _empreinte("historical"), "le module lui-même"),
)


@pytest.mark.parametrize("scene,pourquoi",
                         [(s, p) for _i, s, p in POURQUOI_FULL],
                         ids=[i for i, _s, _p in POURQUOI_FULL])
def test_every_ambiguity_pays_the_full_suite(tmp_path, scene, pourquoi):
    """La propriété est UNE : le moindre doute rend `full`."""
    repo = _stage(tmp_path)
    _says(scene(repo) or repo, "full")


def test_pyproject_is_never_authorised_and_always_pays_the_full_suite(
        tmp_path):
    """LE CRITÈRE HÉRITÉ DE 1b-A, ET IL EST STRUCTUREL.

    Le hook d'observation démarre à l'import de `conftest.py` : pytest lit
    `pyproject.toml` AVANT, donc le fichier n'entre jamais dans la carte
    par observation. Une dépendance qu'on ne sait pas observer doit être
    ÉPINGLÉE — sans quoi, depuis que le périmètre se décide sur l'ensemble
    observé, modifier la configuration même de la suite rendrait `normal`.

    Trois preuves : il est ancré, il n'est pas dans la liste blanche, et le
    modifier rend `full` — même quand on demande explicitement `normal`.
    """
    assert "pyproject.toml" in _manifest()["anchors"]
    assert "pyproject.toml" not in _manifest()["whitelist"]
    repo = _stage(tmp_path)
    _write(repo, "pyproject.toml", "[tool.pytest.ini_options]\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "la configuration de la suite bouge")
    _says(repo, "full")
    _says(repo, "full", extra={"TEST_SCOPE_FORCE": "normal"})


def test_an_enumerated_directory_that_gained_a_file_pays_the_full_suite(
        tmp_path):
    """La composition d'un répertoire énuméré est une dépendance : un
    fichier de plus dans `docs/machine/e2/` change ce que la validation
    historique observe, sans qu'aucun contenu n'ait bougé."""
    repo = _stage(tmp_path)
    cible = list(_manifest()["dirs"])[0]
    _write(repo, f"{cible}/UN-FICHIER-DE-PLUS.json", "{}\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "un fichier de plus dans un répertoire lu")
    _says(repo, "full")


# ============================================================================
# CE QUE L'INVERSION ÉCONOMISE — et qui payait la suite complète hier
# ============================================================================
#
# Sous la liste blanche, seuls QUATRE chemins nommés à la main pouvaient
# rendre `normal` : tout le reste — une doc, un script, un fichier de CI,
# un test sans rapport — payait onze minutes de validation historique.
# Sous l'ensemble observé, ce qui n'est pas observé ne paie pas.
#
# LE GAIN EST BORNÉ, ET IL FAUT LE DIRE : ce routage accélère les
# livraisons documentaires, celles de CI, et les modifications qui
# n'ajoutent aucun fichier sous un répertoire énuméré. Il n'accélère PAS
# l'unité C, dont le répertoire est énuméré et les fichiers observés.

def test_a_document_outside_every_observed_set_runs_the_normal_suite(tmp_path):
    repo = _stage(tmp_path)
    _write(repo, "docs/UNE-NOTE.md", "du texte\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "une note")
    _says(repo, "normal")


def test_modifying_a_ci_script_the_history_never_reads_runs_the_normal_suite(
        tmp_path):
    """`scripts/ci/await_run.sh` n'est ni une ancre, ni dans la clôture, ni
    dans un répertoire énuméré. La validation historique ne peut pas en
    dépendre — la faire payer était le prix d'une liste trop courte."""
    cible = "scripts/ci/await_run.sh"
    manifeste = _manifest()
    for section in ("historical", "anchors", "closure", "files"):
        assert cible not in manifeste[section], (section, cible)
    repo = _stage(tmp_path)
    _write(repo, cible, "#!/usr/bin/env bash\necho modifie\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "un script de CI")
    _says(repo, "normal")


def test_modifying_a_test_the_history_never_loads_runs_the_normal_suite(
        tmp_path):
    """Un test qui n'est ni le module historique, ni une ancre, ni dans la
    clôture : le modifier ne peut rien changer à ce que la validation
    historique fait. Une MODIFICATION ne change aucune composition."""
    cible = "tests/test_qa_gate.py"
    manifeste = _manifest()
    for section in ("historical", "anchors", "closure", "files"):
        assert cible not in manifeste[section], (section, cible)
    repo = _stage(tmp_path)
    _write(repo, cible, "def test_rien():\n    assert True\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "un test sans rapport")
    _says(repo, "normal")


def test_an_addition_outside_every_enumerated_directory_stays_normal(tmp_path):
    """Un fichier NEUF hors des répertoires énumérés ne change aucune
    composition observée. C'est le seul ajout économisable."""
    repo = _stage(tmp_path)
    _write(repo, "docs/tranches/2099-01-01-essai.md", "---\n---\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "un brief de plus")
    _says(repo, "normal")


def test_the_whitelist_is_no_longer_what_decides(tmp_path):
    """LA SURFACE JUMELLE, NOMMÉE. La liste blanche reste dans le
    manifeste, et le test qui prouve sa disjonction la garde ; mais elle
    n'est plus l'autorité de la décision. Le prouver : un chemin qui n'y
    est pas rend quand même `normal`."""
    cible = "docs/UNE-NOTE.md"
    assert cible not in _manifest()["whitelist"]
    repo = _stage(tmp_path)
    _write(repo, cible, "du texte\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "hors liste, et pourtant économisable")
    _says(repo, "normal")


# ============================================================================
# AUCUNE VALEUR NE FORCE `normal`
# ============================================================================

def test_the_force_switch_can_only_ask_for_more(tmp_path):
    """`TEST_SCOPE_FORCE=full` force la suite complète."""
    repo = _stage(tmp_path)
    for relative in _manifest()["whitelist"]:
        _write(repo, relative, "modifié\n")
    _git(repo, "commit", "-qam", "documents")
    _says(repo, "normal")
    _says(repo, "full", extra={"TEST_SCOPE_FORCE": "full"})
    _says(repo, "normal", extra={"TEST_SCOPE_FORCE": "normal"})


#: Les scènes qui DOIVENT rendre `full`, croisées avec les valeurs qu'un
#: appelant pourrait poser pour l'éviter. Le test précédent n'essayait
#: `normal` que sur un diff DÉJÀ `normal` — un no-op. Le cas qui compte est
#: l'inverse. Mesuré : une mutation honorant `normal` survivait aux 23 tests.
FORCE_SCENES = (("hors-liste", _hors_liste),
                ("manifeste-perime", _manifeste_perime),
                ("renommage", _renommage))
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

# LA CARTE ELLE-MÊME — empreintes, existence des entrées, disjonction avec
# les cinq ensembles observés — est prouvée par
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


def test_a_regenerated_manifest_pays_the_full_suite(tmp_path):
    """LE CAS QUE LES EMPREINTES NE PEUVENT PAS ATTRAPER.

    Régénéré dans la même livraison, le manifeste redevient cohérent avec
    un arbre qui a changé : la vérification d'empreintes PASSE, et un
    fichier observé a pourtant bougé. Sans le garde qui refuse toute
    livraison touchant la carte elle-même, ce cas rendrait `normal` — une
    validation historique économisée précisément quand elle est due.
    """
    repo = _stage(tmp_path)
    cible = list(_manifest()["closure"])[0]
    chemin = Path(repo) / cible
    chemin.write_bytes(chemin.read_bytes() + b"\n# un octet de plus\n")
    # La carte est régénérée pour rester cohérente : sans cela, ce serait
    # la scène « manifeste périmé », qui mesure autre chose.
    carte = json.loads(
        (Path(repo) / "tests" / "HISTORICAL-MANIFEST.json").read_text(
            encoding="utf-8"))
    carte["closure"][cible] = hashlib.sha256(
        chemin.read_bytes()).hexdigest()
    (Path(repo) / "tests" / "HISTORICAL-MANIFEST.json").write_text(
        json.dumps(carte, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8")
    _git(repo, "commit", "-qam", "la clôture bouge et la carte suit")
    _says(repo, "full")


def test_a_delivery_touching_only_the_manifest_pays_the_full_suite(tmp_path):
    """LA SCÈNE QUI ISOLE LE GARDE, ET RIEN D'AUTRE.

    Le diff ne porte QUE la carte. Rien d'autre n'a bougé, donc toutes les
    empreintes concordent encore et la vérification du manifeste PASSE :
    seule la comparaison `$path = $MANIFEST` peut refuser ici.

    Elle isole aussi une façon silencieuse de casser ce garde : `$MANIFEST`
    est une constante RELATIVE, et `git diff --name-status` rend des
    chemins relatifs. Une constante absolue ne matcherait jamais, et le
    garde ne se déclencherait plus — sans qu'aucune scène ne tombe si
    aucune ne l'isole.
    """
    repo = _stage(tmp_path)
    carte = Path(repo) / "tests" / "HISTORICAL-MANIFEST.json"
    # Réécrite avec une autre indentation : le CONTENU décrit est le même,
    # les octets non. Le décideur n'a pas à savoir ce qui a changé dans la
    # carte — il refuse qu'elle bouge du tout.
    contenu = json.loads(carte.read_text(encoding="utf-8"))
    carte.write_text(json.dumps(contenu, indent=2, ensure_ascii=False) + "\n",
                     encoding="utf-8")
    _git(repo, "commit", "-qam", "la carte seule bouge")
    statuts = _git(repo, "diff", "--no-renames", "--name-status",
                   "HEAD~1", "HEAD").splitlines()
    assert len(statuts) == 1 and "HISTORICAL-MANIFEST.json" in statuts[0], (
        "la scène ne produit pas un diff limité à la carte", statuts)
    _says(repo, "full")
