"""LE CADRAGE EST UNE PIÈCE DU DÉPÔT, PAS UNE INTENTION DE L'AGENT.

L'unité B2 (PR #438) a coûté 4 396 lignes sur 12 fichiers, 25 morceaux de
revue, 21 minutes de suite puis 16 de contrôle qualité, plusieurs rounds
correctifs — et plusieurs chemins nominal/erreur/repli découverts SEULEMENT
APRÈS le push. Aucune règle n'avait été enfreinte : il n'y en avait pas.
Le cadrage vivait dans la conversation, donc il n'existait pas.

CE QUE CES TESTS EXIGENT
------------------------
**Un brief absent est un refus, jamais un silence.** Une livraison sans
cadrage ne peut pas atteindre la CI coûteuse : c'est le seul endroit où
l'économie se joue, parce qu'après le push tout est déjà payé.

**L'ignorance ne devient jamais un feu vert.** Dépôt illisible, base de
comparaison absente : le contrôle sort en 2, stdout vide. Rendre « valide »
quand on ne SAIT pas ferait passer pour une réponse ce qui est une
ignorance — la classe de défaut que ce dépôt paie en boucle.

**Le brief est UN fichier.** Deux briefs dans une livraison, c'est deux
résultats exécutables : la règle « une livraison = un résultat » se mesure
là, mécaniquement, et pas dans la mémoire de celui qui découpe.

**Un plafond dépassé nomme le plafond.** Un refus qui ne dit pas quelle
borne a sauté oblige à relancer en aveugle.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "ci" / "tranche_brief.py"

#: Le dossier des briefs, écrit ici comme il est écrit dans le script. Deux
#: copies qui divergent se voient — et le script ne prend AUCUN paramètre
#: qui permettrait de lui désigner un autre dossier.
DOSSIER = "docs/tranches"

#: Les plafonds du mandat, recopiés pour qu'un déplacement silencieux
#: tombe ici.
MAX_LIGNES, MAX_BRANCHES, MAX_MORCEAUX = 300, 8, 6

#: La section qui nomme les tests d'effet, et le test que le gabarit nomme.
EFFETS = "Tests d'effet attendus"
TEST_EFFET, NOM_EFFET = "tests/test_effet.py", "test_ca_tombe"

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@l",
       "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]

SECTIONS = [
    "Incertitude décisionnelle réduite",
    "Métrique primaire",
    "Chemin nominal",
    "Chemin d'erreur",
    "Interruption",
    "Reprise",
    "Surfaces jumelles",
    "Doubles nécessaires",
    "Bloqueur MVP contre dette",
    "Tests d'effet attendus",
    "Règle d'arrêt",
]


def _git(repo, *argv):
    done = subprocess.run([*GIT, *argv], cwd=str(repo),
                          capture_output=True, text=True)
    assert done.returncode == 0, (argv, done.stderr)
    return done.stdout.strip()


def _write(repo, relative, body):
    target = Path(repo) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(body, encoding="utf-8")


def _brief(**surcharges) -> str:
    """Un brief valide, que chaque test dégrade sur UN point."""
    entetes = {
        "resultat_executable": "une livraison sans brief ne peut plus être soumise",
        "source_autoritative": "docs/SOURCE.md",
        "lignes_production_estimees": "120",
        "branches_non_nominales": "4",
        "budget_semantique": "3",
    }
    entetes.update({k: v for k, v in surcharges.items() if k != "sections"})
    sections = surcharges.get("sections", SECTIONS)
    effets = surcharges.get("effets", f"{TEST_EFFET}::{NOM_EFFET}")
    tete = "\n".join(f"{k}: {v}" for k, v in entetes.items() if v is not None)
    corps = "\n\n".join(
        f"## {s}\n\n- {effets} — ce qui tomberait." if s == EFFETS
        else f"## {s}\n\ndu contenu réel pour {s}." for s in sections)
    return f"---\n{tete}\n---\n\n# Tranche\n\n{corps}\n"


def _pose_le_test_deffet(repo, nom=None):
    """Le fichier que le brief NOMME. Le préflight vérifie qu'il existe :
    un brief qui promet un test absent promet du vide."""
    _write(repo, TEST_EFFET, f"def {nom or NOM_EFFET}():\n    assert True\n")


def _depot(tmp_path, contenu=None, chemin=None, extras=()):
    """Un dépôt avec `main`, puis une branche de livraison.

    `contenu=None` : la livraison ne porte AUCUN brief.
    """
    repo = tmp_path / "depot"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _write(repo, "docs/SOURCE.md", "la spec\n")
    _write(repo, "lisez.md", "base\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    # `origin/main` est ce que la CI voit : une référence distante, pas une
    # branche locale. Le script doit la trouver là où elle vit réellement.
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "livraison")
    _pose_le_test_deffet(repo)
    _write(repo, "src/quelque_chose.py", "def f():\n    return 1\n")
    if contenu is not None:
        _write(repo, chemin or f"{DOSSIER}/2026-09-08-essai.md", contenu)
    for extra_chemin, extra_contenu in extras:
        _write(repo, extra_chemin, extra_contenu)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "livraison")
    return repo


def _decide(repo):
    return subprocess.run(["python3", str(SCRIPT)], cwd=str(repo),
                          capture_output=True, text=True)


def _valide(repo, attendu=None):
    done = _decide(repo)
    assert done.returncode == 0, (done.stdout, done.stderr)
    chemin = attendu or f"{DOSSIER}/2026-09-08-essai.md"
    assert done.stdout == f"tranche_brief={chemin}\n", repr(done.stdout)


def _ignore(done, motif):
    """Une ignorance : code 2, stdout VIDE, et la raison NOMMÉE.

    Le motif compte plus qu'il n'en a l'air. `python3 script_absent.py`
    sort DÉJÀ en 2 : sans exiger un mot du domaine sur stderr, ces deux
    tests passeraient alors que le script n'existe pas — vert par absence,
    la question 5 de la grille QA retournée contre ses propres tests.
    """
    assert done.returncode == 2, (done.returncode, done.stdout, done.stderr)
    assert done.stdout == "", repr(done.stdout)
    assert motif.lower() in done.stderr.lower(), done.stderr
    assert "can't open file" not in done.stderr, done.stderr


def _refuse(repo, motif):
    """Un refus : code 1, stdout VIDE, et la raison nommée sur stderr.

    stdout vide est la propriété qui compte : le job lit stdout pour
    décider, et un refus bavard sur stdout ressemblerait à une décision.
    """
    done = _decide(repo)
    assert done.returncode == 1, (done.returncode, done.stdout, done.stderr)
    assert done.stdout == "", repr(done.stdout)
    assert motif.lower() in done.stderr.lower(), done.stderr


# ============================================================================
# LE CAS QUI PASSE — et il doit exister, sinon le contrôle est décoratif
# ============================================================================

def test_a_delivery_that_carries_a_valid_brief_is_accepted(tmp_path):
    _valide(_depot(tmp_path, _brief()))


# ============================================================================
# L'ABSENCE — le défaut que B2 a payé
# ============================================================================

def test_a_delivery_without_a_brief_is_refused(tmp_path):
    _refuse(_depot(tmp_path, None), "aucun brief")


def test_two_briefs_are_two_executable_results_and_are_refused(tmp_path):
    repo = _depot(tmp_path, _brief(),
                  extras=[(f"{DOSSIER}/2026-09-08-second.md", _brief())])
    _refuse(repo, "2 briefs")


def test_a_brief_that_only_exists_on_main_does_not_frame_this_delivery(
        tmp_path):
    """Un brief déjà mergé ne cadre pas la livraison suivante.

    Sans cette règle, la première tranche cadrerait toutes les suivantes :
    le fichier resterait présent dans l'arbre et le contrôle le trouverait
    en le CHERCHANT plutôt qu'en le lisant dans le diff.
    """
    repo = tmp_path / "depot"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _write(repo, "docs/SOURCE.md", "la spec\n")
    _write(repo, f"{DOSSIER}/2026-09-01-ancienne.md", _brief())
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "livraison")
    _pose_le_test_deffet(repo)
    _write(repo, "src/quelque_chose.py", "def f():\n    return 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "livraison")
    _refuse(repo, "aucun brief")


# ============================================================================
# LA FORME DU BRIEF — chaque section manquante se nomme
# ============================================================================

@pytest.mark.parametrize("manquante", SECTIONS)
def test_a_missing_section_is_refused_by_name(tmp_path, manquante):
    restantes = [s for s in SECTIONS if s != manquante]
    _refuse(_depot(tmp_path, _brief(sections=restantes)), manquante)


def test_a_section_present_but_empty_is_refused(tmp_path):
    """Un titre sans contenu est la question 5 de la grille QA appliquée au
    cadrage : vert par absence."""
    def bloc(nom):
        if nom == "Reprise":
            return f"## {nom}\n"
        if nom == EFFETS:
            return f"## {nom}\n\n- {TEST_EFFET}::{NOM_EFFET} — ce qui tombe."
        return f"## {nom}\n\ndu contenu réel."
    corps = "\n\n".join(bloc(s) for s in SECTIONS)
    texte = _brief().split("---\n\n")[0] + "---\n\n# Tranche\n\n" + corps + "\n"
    _refuse(_depot(tmp_path, texte), "Reprise")


def test_a_brief_without_front_matter_is_refused(tmp_path):
    corps = "\n\n".join(f"## {s}\n\ndu contenu." for s in SECTIONS)
    _refuse(_depot(tmp_path, f"# Tranche\n\n{corps}\n"), "en-tête")


# ============================================================================
# LES PLAFONDS DU DÉCOUPAGE — dépassés, ils NOMMENT la borne
# ============================================================================

def test_more_than_three_hundred_production_lines_forces_a_split(tmp_path):
    repo = _depot(tmp_path, _brief(lignes_production_estimees=MAX_LIGNES + 1))
    _refuse(repo, "lignes_production_estimees")


def test_exactly_three_hundred_production_lines_still_passes(tmp_path):
    """Le plafond est une borne INCLUSE : un garde qui se déclenche sur le
    cas limite apprend seulement à écrire 299."""
    _valide(_depot(tmp_path, _brief(lignes_production_estimees=MAX_LIGNES)))


def test_more_than_eight_non_nominal_branches_forces_a_split(tmp_path):
    repo = _depot(tmp_path, _brief(branches_non_nominales=MAX_BRANCHES + 1))
    _refuse(repo, "branches_non_nominales")


def test_more_than_six_qa_chunks_forces_a_split(tmp_path):
    repo = _depot(tmp_path, _brief(budget_semantique=MAX_MORCEAUX + 1))
    _refuse(repo, "budget_semantique")


def test_a_ceiling_that_is_not_a_number_is_refused_not_crashed(tmp_path):
    repo = _depot(tmp_path, _brief(lignes_production_estimees="beaucoup"))
    _refuse(repo, "lignes_production_estimees")


def test_a_missing_ceiling_is_refused(tmp_path):
    _refuse(_depot(tmp_path, _brief(budget_semantique=None)),
            "budget_semantique")


# ============================================================================
# LE RÉSULTAT EXÉCUTABLE ET LA SOURCE — les deux champs qu'on ne peut pas
# remplir de travers sans que ça se voie
# ============================================================================

def test_an_empty_executable_result_is_refused(tmp_path):
    _refuse(_depot(tmp_path, _brief(resultat_executable="")),
            "resultat_executable")


def test_an_authoritative_source_that_does_not_exist_is_refused(tmp_path):
    """Citer une source absente est plus dangereux que n'en citer aucune :
    le brief a l'air sourcé."""
    repo = _depot(tmp_path, _brief(source_autoritative="docs/INVENTÉE.md"))
    _refuse(repo, "source_autoritative")


# ============================================================================
# L'IGNORANCE — elle sort en 2, jamais en « valide »
# ============================================================================

def test_no_git_repository_is_an_ignorance_not_a_pass(tmp_path):
    nu = tmp_path / "nu"
    nu.mkdir()
    done = subprocess.run(["python3", str(SCRIPT)], cwd=str(nu),
                          capture_output=True, text=True)
    _ignore(done, "dépôt")


def test_no_comparison_base_is_an_ignorance_not_a_pass(tmp_path):
    """Sans `origin/main`, il n'y a pas de livraison à cadrer — et
    comparer à l'arbre vide ferait paraître AJOUTÉ tout ce qui est
    présent, donc trouverait un brief là où il n'y en a pas."""
    repo = tmp_path / "depot"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _write(repo, f"{DOSSIER}/2026-09-08-essai.md", _brief())
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _ignore(_decide(repo), "origin/main")


# ============================================================================
# LE DÉPÔT S'APPLIQUE SA PROPRE RÈGLE
# ============================================================================

def test_this_repository_holds_a_brief_for_its_own_delivery():
    """La première tranche de ce chantier est cadrée comme elle exige que
    les suivantes le soient. Un framework que son auteur ne s'applique pas
    est une consigne, pas un mécanisme."""
    briefs = sorted((REPO / DOSSIER).glob("*.md"))
    assert briefs, f"{DOSSIER} est vide"


def test_the_script_refuses_to_be_pointed_at_another_folder():
    """Aucun paramètre : un contrôle qu'on peut rediriger est un contrôle
    qu'on peut contourner sans que le diff le montre."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "argparse" not in source
    assert "sys.argv[1" not in source


# ============================================================================
# LA FORME DU LOT — mesurée AVANT la CI coûteuse, plus comptée après
# ============================================================================
#
# CE QUE CETTE MESURE REMPLACE — et ce qu'elle ne touche pas.
#
# Elle remplace la règle de PROSE du Skill `ship` (2026-08-07) : « BATCH.
# One ship loop per theme, not per idea. » Cette règle existait depuis un
# mois et a été enfreinte toute la journée du 15 août — quatre décisions
# produit dans un diff, huit tours de revue. Vincent, ce jour-là :
# « comment on fait si tu ne respectes même pas les règles qu'on a
# établies ? » La réponse honnête : une règle que l'agent doit se rappeler
# ne marche pas. Celle-ci tourne sans lui.
#
# ELLE NE TOUCHE PAS au plafond de douze fichiers du gate QA. Ce plafond
# est inscrit dans la spécification gelée (`MACHINE-V2.md` §2quater.6,
# pré-enregistré sous R5) : il borne les livraisons du mandat de code
# MVP 0, et une spécification gelée ne se modifie jamais pour faire passer
# une livraison. Les deux mesures coexistent parce qu'elles bornent deux
# grandeurs différentes — le nombre de sujets d'une relecture, et le
# volume de code exécutable neuf.
#
# LA DÉCLARATION EST CONFRONTÉE À LA MESURE. Un plafond auto-déclaré ne
# borne rien : celui qui écrit le brief écrit aussi le chiffre. C'est
# l'ÉCART entre `lignes_production_estimees` et les lignes réellement
# ajoutées qui est refusé — et il l'est AVANT la première installation,
# pas quinze minutes plus tard sur un runner déjà payé.

def _depot_avec_code(tmp_path, brief_texte, fichiers):
    """Un dépôt dont la livraison ajoute les fichiers demandés."""
    repo = tmp_path / "depot"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _write(repo, "docs/SOURCE.md", "la spec\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "livraison")
    _pose_le_test_deffet(repo)
    _write(repo, f"{DOSSIER}/2026-09-08-essai.md", brief_texte)
    for chemin, lignes in fichiers:
        _write(repo, chemin, "".join(f"x = {n}\n" for n in range(lignes)))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "livraison")
    return repo


def test_a_batch_too_large_to_review_is_refused_on_its_shape(tmp_path):
    repo = _depot_avec_code(
        tmp_path, _brief(lignes_production_estimees="20"),
        [("src/gros.py", 400)])
    _refuse(repo, "lignes de production")


def test_the_refusal_names_both_numbers_not_just_the_verdict(tmp_path):
    """Un refus qui ne dit pas de combien on dépasse oblige à relancer en
    aveugle — la classe « qui lit la sortie » retournée contre le garde."""
    repo = _depot_avec_code(
        tmp_path, _brief(lignes_production_estimees="20"),
        [("src/gros.py", 400)])
    done = _decide(repo)
    assert "400" in done.stderr and "20" in done.stderr, done.stderr


def test_the_cap_counts_production_code_not_documents_or_tests(tmp_path):
    """Une livraison qui DÉPLACE des documents n'est pas une livraison
    lourde. Le plafond de fichiers comptait le volume ; celui-ci compte le
    code exécutable, qui est la grandeur que la revue paie."""
    repo = _depot_avec_code(
        tmp_path, _brief(lignes_production_estimees="20"),
        [("src/petit.py", 10),
         ("tests/test_petit.py", 900),
         ("docs/un/long/document.md", 900),
         ("deploy/.qa", 1)])
    _valide(repo)


def test_a_delivery_within_its_declared_ceiling_is_accepted(tmp_path):
    """Le plafond refuse une FORME ; il ne remplace pas la revue."""
    repo = _depot_avec_code(
        tmp_path, _brief(lignes_production_estimees="50"),
        [("src/a.py", 20), ("scripts/b.sh", 20)])
    _valide(repo)


# ============================================================================
# CE QUI EST JUGÉ EST CE QUI SERA SOUMIS — l'index, pas seulement l'histoire
# ============================================================================

def test_a_staged_but_uncommitted_delivery_is_judged(tmp_path):
    """Le préflight tourne AVANT le commit ; le job CI, après.

    Comparer la base au dernier COMMIT rendrait « aucun brief » sur une
    livraison préparée mais pas encore committée — un refus qui n'a rien à
    voir avec le cadrage, sur le chemin le plus fréquent. La base est donc
    comparée à l'INDEX : après un `git add`, c'est exactement ce qui sera
    soumis, et après un commit l'index vaut la tête. Les deux mondes lisent
    la même chose.
    """
    repo = tmp_path / "depot"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _write(repo, "docs/SOURCE.md", "la spec\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "livraison")
    _pose_le_test_deffet(repo)
    _write(repo, f"{DOSSIER}/2026-09-08-essai.md", _brief())
    _write(repo, "src/quelque_chose.py", "def f():\n    return 1\n")
    _git(repo, "add", "-A")          # préparé, PAS committé
    _valide(repo)


def test_work_left_unstaged_is_not_judged_as_submitted(tmp_path):
    """Ce qui n'est pas préparé ne part pas : le juger ferait refuser une
    livraison sur un brouillon que le push n'emportera pas."""
    repo = _depot_avec_code(tmp_path, _brief(lignes_production_estimees="20"),
                            [("src/petit.py", 5)])
    _write(repo, "src/enorme.py", "".join(f"x = {n}\n" for n in range(500)))
    _valide(repo)


# ============================================================================
# LE PRÉFLIGHT — ce que le script vérifie EN PLUS du cadrage
# ============================================================================
#
# Réduire les cycles est la finalité du chantier, et un cycle se perd APRÈS
# le push. Ces quatre contrôles sont donc les seuls qui comptent : ils
# tombent avant qu'une minute soit dépensée.
#
# CE QU'ILS NE FONT PAS, ET C'EST DÉLIBÉRÉ. Aucun analyseur statique ne
# prouve ici que toutes les doublures sont strictes ni qu'aucun test n'est
# vacuaire. Ces propriétés sont DÉCLARÉES dans le brief, DÉMONTRÉES par
# leurs tests, et EXAMINÉES par le gate. Les automatiser recréerait la
# sur-ingénierie que ce chantier supprime.

def test_a_brief_naming_a_test_that_does_not_exist_is_refused(tmp_path):
    """Un brief qui promet un test absent promet du vide — et c'est la
    question 5 de la grille QA appliquée au cadrage lui-même."""
    repo = _depot(tmp_path, _brief(effets="tests/test_fantome.py::test_rien"))
    _refuse(repo, "tests/test_fantome.py")


def test_a_named_test_function_that_is_missing_is_refused(tmp_path):
    """Le FICHIER existe, la FONCTION non. Ne vérifier que le fichier
    laisserait passer exactement le cas fréquent : un test renommé."""
    repo = _depot(tmp_path,
                  _brief(effets=f"{TEST_EFFET}::test_qui_na_jamais_existe"))
    _refuse(repo, "test_qui_na_jamais_existe")


def test_a_brief_that_names_no_effect_test_at_all_is_refused(tmp_path):
    """« Tests d'effet attendus » rempli de prose sans un seul chemin de
    test est un contrôle vert par absence."""
    repo = _depot(tmp_path, _brief(effets="on verra bien"))
    _refuse(repo, "aucun test d'effet")


def test_a_delivery_within_its_semantic_budget_passes(tmp_path):
    repo = _depot_avec_code(tmp_path, _brief(budget_semantique="6"),
                            [("src/a.py", 10)])
    _valide(repo)


def test_more_real_chunks_than_the_declared_budget_is_refused(tmp_path):
    """Le budget sémantique cessait d'être une déclaration : il est
    confronté au découpage RÉEL du diff, avec le découpeur du gate — un
    seul découpeur, jamais deux qui prétendraient mesurer la même chose."""
    repo = _depot_avec_code(tmp_path, _brief(budget_semantique="1"),
                            [(f"docs/note{n}.md", 900) for n in range(6)])
    _refuse(repo, "budget_semantique")


# LES FAUSSES CLÉS SONT ASSEMBLÉES À L'EXÉCUTION, et c'est le seul moyen
# d'avoir les deux : un scan qui couvre AUSSI `tests/`, et des tests qui
# l'exercent. Écrites en clair, elles feraient refuser cette livraison par
# son propre scan — et l'exemption de `tests/` qu'on serait tenté d'ajouter
# ouvrirait la porte à la vraie clé collée dans un test.
_FAUSSE_PRIVEE = "-----BEGIN OPENSSH PRIVATE" + " KEY-----\nb3BlbnNza\n"
_FAUSSE_API = ("ANTHROPIC_API" + "_KEY = " + chr(34) + "sk-" + "ant-api03-"
               + "AAAABBBBCCCCDDDDEEEEFFFF" + chr(34) + "\n")


def test_a_private_key_in_the_diff_is_refused(tmp_path):
    repo = _depot_avec_code(tmp_path, _brief(), [])
    _write(repo, "deploy/notes.md", _FAUSSE_PRIVEE)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "oups")
    _refuse(repo, "secret")


def test_an_api_key_assignment_is_refused(tmp_path):
    repo = _depot_avec_code(tmp_path, _brief(), [])
    _write(repo, "src/conf.py", _FAUSSE_API)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "oups")
    _refuse(repo, "secret")


def test_the_scan_covers_tests_too(tmp_path):
    """Le scan ne connaît pas d'exemption de répertoire. Une vraie clé
    collée dans un test est une vraie clé dans le dépôt."""
    repo = _depot_avec_code(tmp_path, _brief(), [])
    _write(repo, "tests/test_bidon.py", _FAUSSE_PRIVEE)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "oups")
    _refuse(repo, "secret")


def test_a_sha256_in_a_manifest_is_not_a_secret(tmp_path):
    """LE SCAN DOIT SE TAIRE SUR CE DÉPÔT. Il est plein d'empreintes
    sha256 — manifeste historique, artefact de mutation, registre de gel.
    Un scan qui crie sur chacune serait débranché en une journée, et un
    garde qu'on débranche ne garde rien."""
    repo = _depot_avec_code(tmp_path, _brief(), [])
    _write(repo, "tests/CARTE.json",
           '{"machine": "%s"}\n' % ("a1b2c3d4" * 8))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "carte")
    _valide(repo)


# ============================================================================
# LA CLÔTURE — remplie APRÈS le merge, donc par la livraison suivante
# ============================================================================
#
# « Un seul brief par livraison » comptait les briefs AJOUTÉS **et**
# MODIFIÉS. Remplir la clôture d'un brief déjà mergé aurait donc fait
# refuser la livraison suivante pour « deux résultats exécutables » : le
# mécanisme de mesure aurait bloqué le mécanisme qu'il mesure, dès la
# deuxième livraison.
#
# CE QUI CADRE UNE LIVRAISON EST UN BRIEF AJOUTÉ. Un brief modifié est une
# correction du cadrage en cours, ou une clôture remplie après coup.

def test_filling_an_older_briefs_closure_is_not_a_second_result(tmp_path):
    repo = tmp_path / "depot"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _write(repo, "docs/SOURCE.md", "la spec\n")
    _pose_le_test_deffet(repo)
    _write(repo, f"{DOSSIER}/2026-09-01-ancienne.md", _brief())
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "livraison")
    _write(repo, f"{DOSSIER}/2026-09-01-ancienne.md",
           _brief() + "\n## Clôture\n\ncycles_ci: 2\n")
    _write(repo, f"{DOSSIER}/2026-09-08-essai.md", _brief())
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "livraison")
    _valide(repo)


def test_two_added_briefs_are_still_two_results(tmp_path):
    """La règle qui compte n'a pas bougé : deux CADRAGES restent deux
    résultats exécutables."""
    repo = _depot(tmp_path, _brief(),
                  extras=[(f"{DOSSIER}/2026-09-08-second.md", _brief())])
    _refuse(repo, "2 briefs")


# ============================================================================
# UNE SOUS-CHAÎNE N'EST PAS UNE FONCTION (gate QA, 2026-09-08)
# ============================================================================
#
# Constat BLOCKER du gate sur cette livraison même : `f"def {nom}(" in source`
# prend pour preuve d'existence ce qui peut n'être qu'un commentaire. « voir
# def test_x() pour l'exemple » faisait passer un test qui n'existe pas —
# vert par absence, dans le contrôle écrit CONTRE le vert par absence.
#
# Et l'existence ne suffit pas : un test désactivé par un décorateur, ou
# dont le corps est vide, EXISTE et ne protège rien.

def test_a_test_named_only_in_a_comment_does_not_count(tmp_path):
    repo = _depot(tmp_path, _brief())
    _write(repo, TEST_EFFET,
           "# voir def test_ca_tombe() pour l'exemple\n"
           "def autre_chose():\n    pass\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "commentaire")
    _refuse(repo, NOM_EFFET)


def test_a_disabled_effect_test_does_not_count(tmp_path):
    repo = _depot(tmp_path, _brief())
    _write(repo, TEST_EFFET,
           f"import pytest\n\n\n@pytest.mark.skip\ndef {NOM_EFFET}():\n"
           "    assert True\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "désactivé")
    _refuse(repo, "désactivée")


def test_an_emptied_effect_test_does_not_count(tmp_path):
    repo = _depot(tmp_path, _brief())
    _write(repo, TEST_EFFET,
           f'def {NOM_EFFET}():\n    """on verra plus tard."""\n')
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "vidé")
    _refuse(repo, "corps vide")


def test_an_unquoted_env_style_key_is_refused(tmp_path):
    """Constat DETTE du gate : le motif générique exigeait des guillemets,
    donc la forme `.env` — `API_KEY=sk-live-xxxx` — passait."""
    repo = _depot_avec_code(tmp_path, _brief(), [])
    _write(repo, "deploy/env.example",
           "API" + "_KEY=" + "AAAABBBBCCCCDDDDEEEEFFFF\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "oups")
    _refuse(repo, "secret")
