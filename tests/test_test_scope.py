"""LA DÉCISION DE PÉRIMÈTRE — quelle suite ce commit doit-il payer ?

Le job de tests met une vingtaine de minutes, dont l'essentiel dans UNE
validation historique : `tests/test_e2_adapter.py` rejoue l'archive réelle
et le moteur de recherche. Une livraison qui ne touche qu'un document paie
aujourd'hui exactement le même prix qu'une livraison qui touche le moteur.

Ce module décide, et il décide FAIL-CLOSED : la seule réponse qui ÉCONOMISE
est `normal`, et elle exige que TOUT soit connu. Le moindre doute — un
fichier hors liste, un renommage, une suppression, un diff vide, une base
introuvable, un manifeste périmé — rend `full`. Se tromper vers `full` coûte
des minutes ; se tromper vers `normal` laisse passer du code non validé.

CE QUE LA LISTE BLANCHE N'EST PAS
----------------------------------
Elle n'est pas une liste de répertoires, et elle ne préautorise AUCUN
fichier absent. Un fichier qui n'existe pas encore — ceux de la seconde
moitié de la sonde, par exemple — ne peut pas y figurer : une liste fermée
n'accorde jamais aujourd'hui une permission à un fichier futur. Sa création
rendra `full`, et c'est le comportement voulu.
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

#: Des fichiers qui n'existent PAS sur `main` et n'ont donc rien à faire
#: dans la liste blanche. Les deux premiers sont ceux de la seconde moitié
#: de la sonde, dont la création doit rendre `full`.
FUTURS = ("src/openinterests/research/machine/transcript.py",
          "tests/test_transcript.py",
          "src/openinterests/research/machine/inexistant.py")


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
            + list(manifest["historical"]) + list(manifest["closure"]):
        source = REPO / relative
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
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
# LE SEUL CHEMIN QUI ÉCONOMISE — et tout ce qui l'interdit
# ============================================================================

def test_a_diff_entirely_inside_the_whitelist_runs_the_normal_suite(tmp_path):
    """La seule réponse qui économise, et elle exige que TOUT soit connu."""
    repo = _stage(tmp_path)
    for relative in _manifest()["whitelist"]:
        _write(repo, relative, "modifié\n")
    _git(repo, "commit", "-qam", "documents")
    _says(repo, "normal")


def test_one_unknown_file_is_enough_to_pay_the_full_suite(tmp_path):
    """Un seul chemin hors liste suffit : la décision n'est pas une
    majorité, c'est une conjonction."""
    repo = _stage(tmp_path)
    _write(repo, _manifest()["whitelist"][0], "modifié\n")
    _write(repo, "src/openinterests/quelque_chose.py", "X = 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "un document et du code")
    _says(repo, "full")


@pytest.mark.parametrize("futur", FUTURS)
def test_a_file_that_does_not_exist_yet_is_never_pre_authorised(tmp_path,
                                                               futur):
    """UNE LISTE FERMÉE N'ACCORDE JAMAIS UNE PERMISSION À UN FICHIER FUTUR.

    Les fichiers de la seconde moitié de la sonde n'existent pas sur
    `main` : les inscrire d'avance donnerait aujourd'hui un droit à un
    contenu que personne n'a lu. Leur création rend `full`.
    """
    assert futur not in _manifest()["whitelist"]
    repo = _stage(tmp_path)
    _write(repo, futur, "à venir\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "un fichier neuf")
    _says(repo, "full")


def test_a_rename_pays_the_full_suite(tmp_path):
    """Un renommage n'est pas une modification : le fichier de destination
    n'a jamais été jugé sous ce nom, et celui d'origine disparaît d'un
    ensemble que quelqu'un a peut-être déclaré ailleurs."""
    repo = _stage(tmp_path)
    liste = _manifest()["whitelist"]
    _git(repo, "mv", liste[0], liste[0] + ".renomme")
    _git(repo, "commit", "-qm", "renommage")
    _says(repo, "full")


def test_a_deletion_pays_the_full_suite(tmp_path):
    """Une suppression retire un fichier de la liste sans que la liste le
    sache : ce qui la vérifiait ne la vérifie plus."""
    repo = _stage(tmp_path)
    _git(repo, "rm", "-q", _manifest()["whitelist"][0])
    _git(repo, "commit", "-qm", "suppression")
    _says(repo, "full")


def test_an_empty_diff_pays_the_full_suite(tmp_path):
    """Rien n'a changé par rapport à la base ? Alors on ne sait pas ce
    qu'on juge. « Je ne vois aucun changement » n'est pas « il n'y a rien
    de risqué »."""
    repo = _stage(tmp_path)
    _says(repo, "full")


def test_a_missing_merge_base_pays_the_full_suite(tmp_path):
    """Sans base de comparaison, il n'y a pas de diff — donc pas de
    décision. Une erreur git ne se range jamais du côté qui arrange."""
    repo = _stage(tmp_path)
    _write(repo, _manifest()["whitelist"][0], "modifié\n")
    _git(repo, "commit", "-qam", "un document")
    _git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    _says(repo, "full")


def test_running_outside_a_repository_pays_the_full_suite(tmp_path):
    """Et hors dépôt, la même règle."""
    ailleurs = tmp_path / "nulle-part"
    ailleurs.mkdir()
    (ailleurs / "scripts" / "ci").mkdir(parents=True)
    (ailleurs / "scripts" / "ci" / "test_scope.sh").write_text(
        SCOPE.read_text(encoding="utf-8"), encoding="utf-8")
    _says(ailleurs, "full")


def test_the_force_switch_can_only_ask_for_more(tmp_path):
    """`TEST_SCOPE_FORCE=full` force la suite complète. Il n'existe AUCUN
    interrupteur qui force `normal` : un interrupteur qui économise est un
    interrupteur qui, un jour, économisera la mauvaise fois."""
    repo = _stage(tmp_path)
    for relative in _manifest()["whitelist"]:
        _write(repo, relative, "modifié\n")
    _git(repo, "commit", "-qam", "documents")
    _says(repo, "normal")
    _says(repo, "full", extra={"TEST_SCOPE_FORCE": "full"})
    _says(repo, "normal", extra={"TEST_SCOPE_FORCE": "normal"})


# ============================================================================
# LE MANIFESTE — périmé veut dire `full`, jamais « probablement bon »
# ============================================================================

def test_a_manifest_that_no_longer_matches_the_tree_pays_the_full_suite(
        tmp_path):
    """Le manifeste porte l'empreinte de chaque fichier historique et de sa
    clôture d'imports. Un octet qui bouge sans que le manifeste soit
    régénéré veut dire que la décision s'appuie sur une carte périmée."""
    repo = _stage(tmp_path)
    cible = list(_manifest()["closure"])[0]
    _write(repo, cible, (Path(repo) / cible).read_text(encoding="utf-8")
           + "\n# un octet de plus\n")
    _git(repo, "commit", "-qam", "le moteur bouge")
    _says(repo, "full")


def test_a_manifest_missing_a_declared_file_pays_the_full_suite(tmp_path):
    """Un fichier déclaré mais absent : la carte parle d'un territoire qui
    n'existe plus."""
    repo = _stage(tmp_path)
    _git(repo, "rm", "-q", list(_manifest()["closure"])[0])
    _git(repo, "commit", "-qm", "on retire un module de la clôture")
    _says(repo, "full")


def test_an_unreadable_manifest_pays_the_full_suite(tmp_path):
    repo = _stage(tmp_path)
    (Path(repo) / "tests" / "HISTORICAL-MANIFEST.json").write_text(
        "{ pas du json", encoding="utf-8")
    _git(repo, "commit", "-qam", "manifeste illisible")
    _says(repo, "full")


def test_the_committed_manifest_matches_the_tree_it_describes():
    """Et sur le dépôt réel, il est à jour — sinon toute livraison serait
    `full` pour une raison qui n'a rien à voir avec elle."""
    manifest = _manifest()
    for section in ("historical", "closure"):
        for relative, digest in manifest[section].items():
            path = REPO / relative
            assert path.is_file(), (section, relative)
            assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, \
                (section, relative)


# ============================================================================
# LA LISTE BLANCHE — des FICHIERS, existants, et disjoints de l'historique
# ============================================================================

def test_every_whitelist_entry_exists_and_is_a_file():
    """Pas un répertoire, pas un motif, pas un chemin espéré."""
    for relative in _manifest()["whitelist"]:
        path = REPO / relative
        assert path.exists(), relative
        assert path.is_file(), f"{relative} n'est pas un fichier"


def test_no_whitelist_entry_is_a_directory_shaped_path():
    """Un répertoire dans la liste autoriserait tout ce qu'on y déposera
    demain — c'est la préautorisation d'un fichier futur, sous un autre
    nom."""
    for relative in _manifest()["whitelist"]:
        assert not relative.endswith("/"), relative
        assert "*" not in relative and "?" not in relative, relative


def test_the_whitelist_never_meets_what_the_historical_tests_read():
    """L'INVARIANT CENTRAL. Si un fichier autorisé était lu par la
    validation historique, le modifier sauterait précisément le contrôle
    qui en dépend."""
    manifest = _manifest()
    blanche = set(manifest["whitelist"])
    assert blanche.isdisjoint(set(manifest["historical"]))
    assert blanche.isdisjoint(set(manifest["closure"]))
    for relative in blanche:
        for prefix in manifest["reads"]:
            assert not relative.startswith(prefix), (relative, prefix)


def test_the_transitive_import_closure_is_disjoint_from_the_whitelist():
    """Et la disjonction porte sur la fermeture TRANSITIVE : un module que
    la validation historique importe indirectement compte autant que celui
    qu'elle nomme."""
    manifest = _manifest()
    closure = set(manifest["closure"])
    assert closure, "clôture vide — le manifeste ne décrit rien"
    assert closure.isdisjoint(set(manifest["whitelist"]))
    for relative in closure:
        assert relative.startswith("src/"), relative


# ============================================================================
# LA POPULATION — normal + historique = la suite, sans perte ni doublon
# ============================================================================
#
# C'est l'invariant qui rend l'économie honnête. Séparer une suite en deux
# invocations est une occasion de PERDRE des tests — un module que ni l'une
# ni l'autre ne collecte disparaît en silence, et la suite reste verte. Ces
# tests comparent les populations NOMMÉMENT, pas par leur nombre.

def _collected(*extra) -> set:
    # `sys.executable`, JAMAIS `python` : le nom dépend du `PATH` de
    # l'appelant, et un test qui dépend du PATH mesure l'environnement au
    # lieu du code. Il est passé de vert à erreur rien qu'en lançant la
    # suite autrement.
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "--collect-only", "-q",
         "-p", "no:cacheprovider", *extra],
        cwd=str(REPO), capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    return {line.strip() for line in done.stdout.splitlines()
            if "::" in line and not line.startswith(" ")}


@pytest.fixture(scope="module")
def populations():
    return (_collected(), _collected("-m", "not historical"),
            _collected("-m", "historical"))


def test_the_two_invocations_cover_the_reference_population(populations):
    """SANS PERTE. Leur union est exactement la suite complète : aucun test
    ne tombe entre les deux invocations."""
    reference, normal, historical = populations
    assert reference, "population de référence vide — la mesure ne dit rien"
    assert normal | historical == reference, {
        "perdus": sorted(reference - (normal | historical)),
        "inventés": sorted((normal | historical) - reference)}


def test_no_test_is_executed_twice(populations):
    """SANS DOUBLON. Leur intersection est vide : `pytest tests` suivi de
    `pytest -m historical` exécuterait la validation historique DEUX fois,
    et paierait deux fois ce lot cherche à payer une."""
    _reference, normal, historical = populations
    assert normal.isdisjoint(historical), sorted(normal & historical)


def test_the_normal_selection_excludes_exactly_the_historical_modules(
        populations):
    """Et la frontière est celle du manifeste : les tests écartés du mode
    normal sont exactement ceux des modules déclarés historiques — ni un de
    plus, ni un de moins."""
    reference, normal, _historical = populations
    declares = set(_manifest()["historical"])
    ecartes = {node.split("::")[0] for node in reference - normal}
    assert ecartes == declares, {"écartés": sorted(ecartes),
                                 "déclarés": sorted(declares)}


def test_the_historical_selection_holds_only_the_declared_modules(
        populations):
    """La réciproque : rien d'autre n'est entré dans l'invocation
    historique."""
    _reference, _normal, historical = populations
    assert {node.split("::")[0] for node in historical} \
        == set(_manifest()["historical"])
