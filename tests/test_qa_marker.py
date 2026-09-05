"""LA DÉCISION « CE COMMIT PORTE-T-IL LE MARQUEUR ? » — calculée, jamais lue.

La première topologie posait la question à la charge utile de l'événement :
`contains(github.event.head_commit.modified, 'deploy/.qa')`. **Le payload
`push` exposé à GitHub Actions ne porte pas `added`, `removed` ni
`modified`** — confirmé par la documentation. La condition était donc
toujours fausse, et le contrôle qualité n'a jamais démarré, alors que le
commit modifiait bien le marqueur.

La leçon dépasse le champ manquant : un filtre `paths:` de déclencheur est
calculé par GitHub, côté serveur, sur tout le push. Une lecture du
`head_commit` ne l'est pas. Remplacer l'un par l'autre n'était pas une
équivalence — c'est la même vérité tenue sur une surface et pas sur sa
jumelle, la classe de défaut que ce dépôt paie en boucle.

D'où ce script : la décision est CALCULÉE avec git, sur les objets réels du
commit de tête et de son premier parent, dans le job qui a déjà fait le
checkout.

CE QUE CES TESTS EXIGENT, ET QUI EST LE CŒUR
----------------------------------------------
**Aucun cas indécidable ne devient `false`.** Un `false` est une décision :
« ce commit ne demande pas de contrôle ». Rendre `false` quand on ne SAIT
pas — parent absent, objet illisible, dépôt superficiel — ferait passer
pour une réponse ce qui est une ignorance, et une livraison passerait sans
verdict sans que rien ne le dise. L'ignorance sort en erreur, stdout vide.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "ci" / "qa_marker.sh"

#: Le chemin du marqueur, écrit ici comme il est écrit dans le script. Deux
#: copies qui divergent se voient — et le script ne prend AUCUN paramètre
#: qui permettrait de le remplacer.
MARKER = "deploy/.qa"

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@l",
       "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]


def _git(repo, *argv):
    done = subprocess.run([*GIT, *argv], cwd=str(repo),
                          capture_output=True, text=True)
    assert done.returncode == 0, (argv, done.stderr)
    return done.stdout.strip()


def _write(repo, relative, body):
    target = Path(repo) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(body, encoding="utf-8")


def _commit(repo, message="c"):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


def _fresh(tmp_path, name="depot"):
    repo = tmp_path / name
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    return repo


def _decide(repo):
    """La décision, telle que le job la lira."""
    return subprocess.run(["bash", str(SCRIPT)], cwd=str(repo),
                          capture_output=True, text=True)


def _says(repo, expected):
    done = _decide(repo)
    assert done.returncode == 0, done.stderr
    assert done.stdout == f"qa_requested={expected}\n", repr(done.stdout)


def _refuses(repo):
    """Ce que doit faire l'ignorance : sortir en erreur, sans rien dire sur
    stdout — surtout pas `false`."""
    done = _decide(repo)
    assert done.returncode != 0, (done.stdout, done.stderr)
    assert done.stdout == "", repr(done.stdout)
    assert done.stderr.strip(), "un refus muet est indiscernable d'un succès"


# ============================================================================
# LE COMMIT RACINE — comparé à l'arbre vide, parce qu'il n'a pas de parent
# ============================================================================

def test_a_root_commit_without_the_marker_asks_for_nothing(tmp_path):
    repo = _fresh(tmp_path)
    _write(repo, "lisez.md", "rien\n")
    _commit(repo)
    _says(repo, "false")


def test_a_root_commit_that_brings_the_marker_asks_for_the_gate(tmp_path):
    """Un dépôt neuf dont le tout premier commit porte le marqueur : il n'y
    a pas de parent auquel comparer, et l'arbre vide est la seule
    comparaison honnête."""
    repo = _fresh(tmp_path)
    _write(repo, MARKER, "2026-09-04T00:00:00Z\n")
    _commit(repo)
    _says(repo, "true")


# ============================================================================
# LE CAS ORDINAIRE — comparé au premier parent
# ============================================================================

def test_adding_the_marker_asks_for_the_gate(tmp_path):
    repo = _fresh(tmp_path)
    _write(repo, "lisez.md", "rien\n")
    _commit(repo)
    _write(repo, MARKER, "2026-09-04T00:00:00Z\n")
    _commit(repo, "marqueur")
    _says(repo, "true")


def test_modifying_the_marker_asks_for_the_gate(tmp_path):
    repo = _fresh(tmp_path)
    _write(repo, MARKER, "2026-09-04T00:00:00Z\n")
    _commit(repo)
    _write(repo, MARKER, "2026-09-04T11:11:11Z\n")
    _commit(repo, "horodatage neuf")
    _says(repo, "true")


def test_a_commit_that_leaves_the_marker_alone_asks_for_nothing(tmp_path):
    """Le marqueur EXISTE et n'a pas bougé : ce n'est pas une livraison à
    juger. Répondre `true` ferait tourner un contrôle que personne n'a
    demandé, sur chaque push."""
    repo = _fresh(tmp_path)
    _write(repo, MARKER, "2026-09-04T00:00:00Z\n")
    _commit(repo)
    _write(repo, "src/x.py", "X = 1\n")
    _commit(repo, "du code, sans marqueur")
    _says(repo, "false")


def test_code_and_marker_in_the_same_commit_ask_for_the_gate(tmp_path):
    """LE CAS NORMAL DE CE DÉPÔT — « le marqueur voyage dans le commit de
    code, jamais seul » : une seule suite, un seul SHA jugé."""
    repo = _fresh(tmp_path)
    _write(repo, "lisez.md", "rien\n")
    _commit(repo)
    _write(repo, "src/x.py", "X = 1\n")
    _write(repo, MARKER, "2026-09-04T11:11:11Z\n")
    _commit(repo, "code + marqueur")
    _says(repo, "true")


def test_only_the_head_commit_counts_in_a_push_of_several(tmp_path):
    """Un push peut porter plusieurs commits. Le SHA jugé est celui de
    TÊTE : un marqueur touché deux commits plus tôt a déjà eu son
    contrôle, et le rejouer jugerait un diff que personne ne soumet."""
    repo = _fresh(tmp_path)
    _write(repo, "lisez.md", "rien\n")
    _commit(repo)
    _write(repo, MARKER, "2026-09-04T00:00:00Z\n")
    _commit(repo, "marqueur")
    _write(repo, "src/x.py", "X = 1\n")
    _commit(repo, "du code après")
    _says(repo, "false")


def test_a_merge_commit_is_compared_to_its_first_parent(tmp_path):
    """Un merge compare à son PREMIER parent — la branche sur laquelle on
    livre. Comparer au second ferait apparaître comme « ajouté » tout ce
    que la branche fusionnée n'avait pas."""
    repo = _fresh(tmp_path)
    _write(repo, "lisez.md", "rien\n")
    _commit(repo)
    _git(repo, "checkout", "-q", "-b", "cote")
    _write(repo, "src/y.py", "Y = 1\n")
    _commit(repo, "sur la branche")
    _git(repo, "checkout", "-q", "main")
    _write(repo, "src/x.py", "X = 1\n")
    _commit(repo, "sur main")
    _git(repo, "merge", "--no-ff", "-q", "-m", "merge", "cote")
    assert len(_git(repo, "rev-list", "--parents", "-n", "1", "HEAD")
               .split()) == 3, "la mise en scène n'a pas produit de merge"
    _says(repo, "false")


def test_a_merge_that_brings_the_marker_asks_for_the_gate(tmp_path):
    repo = _fresh(tmp_path)
    _write(repo, "lisez.md", "rien\n")
    _commit(repo)
    _git(repo, "checkout", "-q", "-b", "cote")
    _write(repo, MARKER, "2026-09-04T00:00:00Z\n")
    _commit(repo, "marqueur sur la branche")
    _git(repo, "checkout", "-q", "main")
    _write(repo, "src/x.py", "X = 1\n")
    _commit(repo, "sur main")
    _git(repo, "merge", "--no-ff", "-q", "-m", "merge", "cote")
    _says(repo, "true")


def test_deleting_the_marker_asks_for_nothing(tmp_path):
    """Une SUPPRESSION n'est pas une demande de contrôle. Un marqueur
    retiré ne soumet rien à juger — et le traiter comme une modification
    ferait tourner le gate sur un commit qui vient de retirer le seul
    signal qui l'autorise."""
    repo = _fresh(tmp_path)
    _write(repo, MARKER, "2026-09-04T00:00:00Z\n")
    _commit(repo)
    (Path(repo) / MARKER).unlink()
    _commit(repo, "sans marqueur")
    _says(repo, "false")


# ============================================================================
# CE QU'ON NE SAIT PAS NE DEVIENT JAMAIS `false`
# ============================================================================

def test_a_shallow_clone_without_the_parent_refuses_to_decide(tmp_path):
    """`fetch-depth: 1` coupe l'histoire : le parent du commit de tête
    n'est pas là, et git présente ce commit comme s'il n'avait PAS de
    parent. Le prendre pour un commit racine ferait comparer à l'arbre vide
    — et tout fichier présent paraîtrait « ajouté ».

    L'URL est `file://` : un chemin nu fait un clone local par liens durs,
    qui n'est pas superficiel du tout et ne mettrait rien en scène.
    """
    origine = _fresh(tmp_path, "origine")
    _write(origine, "lisez.md", "rien\n")
    _commit(origine)
    _write(origine, "src/x.py", "X = 1\n")
    _commit(origine, "du code, sans marqueur")

    clone = tmp_path / "clone"
    done = subprocess.run([*GIT, "clone", "-q", "--depth", "1",
                           f"file://{origine}", str(clone)],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert _git(clone, "rev-parse", "--is-shallow-repository") == "true", (
        "la mise en scène est fausse : le clone n'est pas superficiel")
    _refuses(clone)


def test_a_shallow_clone_of_depth_two_can_decide(tmp_path):
    """… et la profondeur 2 suffit : c'est exactement ce que le checkout
    demande. Un refus ici bloquerait toutes les livraisons."""
    origine = _fresh(tmp_path, "origine")
    _write(origine, "lisez.md", "rien\n")
    _commit(origine)
    _write(origine, MARKER, "2026-09-04T00:00:00Z\n")
    _commit(origine, "marqueur")

    clone = tmp_path / "clone"
    done = subprocess.run([*GIT, "clone", "-q", "--depth", "2",
                           f"file://{origine}", str(clone)],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert _git(clone, "rev-parse", "--is-shallow-repository") == "true"
    _says(clone, "true")


def test_a_tree_with_no_readable_commit_refuses_to_decide(tmp_path):
    """Un dépôt sans commit : il n'y a pas de tête à lire. « Je n'ai pas pu
    regarder » n'est pas « rien n'a changé »."""
    _refuses(_fresh(tmp_path))


def test_a_head_pointing_at_nothing_refuses_to_decide(tmp_path):
    """Un objet inexploitable — ici une tête qui désigne un SHA absent.
    Aucune décision ne sort de là."""
    repo = _fresh(tmp_path)
    _write(repo, "lisez.md", "rien\n")
    _commit(repo)
    (Path(repo) / ".git" / "refs" / "heads" / "main").write_text(
        "0" * 40 + "\n", encoding="utf-8")
    _refuses(repo)


#: Les noms qu'un appelant pourrait raisonnablement essayer pour déplacer
#: la décision sur un autre fichier. La liste n'a pas à être exhaustive :
#: le script ne lit AUCUNE variable, et c'est ce que ces essais mesurent.
INJECTIONS = ("QA_MARKER", "MARKER", "QA_MARKER_PATH", "MARKER_PATH",
              "QA_FILE", "GATE_MARKER", "OI_QA_MARKER")


def _decide_with(repo, argv=(), extra=None):
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
           "HOME": str(repo)}
    env.update(extra or {})
    return subprocess.run(["bash", str(SCRIPT), *argv], cwd=str(repo),
                          capture_output=True, text=True, env=env)


def _repo_touching(tmp_path, name, relative):
    """Un dépôt dont le dernier commit touche `relative`, et rien d'autre."""
    repo = _fresh(tmp_path, name)
    _write(repo, "lisez.md", "rien\n")
    _commit(repo)
    _write(repo, relative, "2026-09-05T00:00:00Z\n")
    _commit(repo, f"touche {relative}")
    return repo


@pytest.mark.parametrize("variable", INJECTIONS)
def test_no_environment_variable_moves_the_decision_onto_another_file(
        tmp_path, variable):
    """LE CHEMIN EST AUTORITAIRE, ET C'EST UN EFFET QU'ON MESURE.

    Les deux assertions précédentes lisaient le TEXTE du script — « le mot
    `QA_MARKER` n'y figure pas », « `$1` n'y figure pas ». Une assertion
    sur du texte ne tient pas une propriété : il suffisait de lire la
    variable sous un autre nom pour la contourner sans faire rougir quoi
    que ce soit. C'est exactement le défaut que le contrôle qualité a
    nommé deux fois sur cette livraison.

    Ici, le dernier commit touche `deploy/.autre` et RIEN d'autre. Si une
    variable pouvait déplacer la décision, le script dirait `true`.
    """
    repo = _repo_touching(tmp_path, f"env-{variable}", "deploy/.autre")
    done = _decide_with(repo, extra={variable: "deploy/.autre"})
    assert done.returncode == 0, done.stderr
    assert done.stdout == "qa_requested=false\n", (variable, done.stdout)


@pytest.mark.parametrize("variable", INJECTIONS)
def test_no_environment_variable_hides_a_real_marker_change(tmp_path,
                                                            variable):
    """Et l'inverse, qui est le vrai danger : détourner la décision AILLEURS
    pour qu'un marqueur réellement modifié passe inaperçu. Le contrôle
    serait sauté sur une livraison qui le demandait."""
    repo = _repo_touching(tmp_path, f"cache-{variable}", MARKER)
    done = _decide_with(repo, extra={variable: "deploy/.autre"})
    assert done.returncode == 0, done.stderr
    assert done.stdout == "qa_requested=true\n", (variable, done.stdout)


def test_no_positional_argument_moves_the_decision(tmp_path):
    """Un paramètre positionnel non plus : le script ne prend aucun
    argument, et lui en donner un ne change pas ce qu'il regarde."""
    ailleurs = _repo_touching(tmp_path, "arg-ailleurs", "deploy/.autre")
    assert _decide_with(ailleurs, argv=("deploy/.autre",)).stdout \
        == "qa_requested=false\n"
    vrai = _repo_touching(tmp_path, "arg-vrai", MARKER)
    assert _decide_with(vrai, argv=("deploy/.autre",)).stdout \
        == "qa_requested=true\n"


def test_every_injection_attempt_leaves_the_two_answers_intact(tmp_path):
    """Et l'ensemble des tentatives réunies ne change rien : le script rend
    les mêmes deux réponses que sans elles."""
    toutes = {name: "deploy/.autre" for name in INJECTIONS}
    ailleurs = _repo_touching(tmp_path, "toutes-ailleurs", "deploy/.autre")
    assert _decide_with(ailleurs, argv=("x", "y"), extra=toutes).stdout \
        == "qa_requested=false\n"
    vrai = _repo_touching(tmp_path, "toutes-vrai", MARKER)
    assert _decide_with(vrai, argv=("x", "y"), extra=toutes).stdout \
        == "qa_requested=true\n"
