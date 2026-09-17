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
#: tombe ici. Depuis la recalibration du 2026-09-16, les lignes en ont
#: DEUX : une cible de planification, et un refus dur au-delà duquel le
#: découpage n'est plus négociable.
CIBLE_LIGNES, MAX_LIGNES = 300, 450
MAX_BRANCHES, MAX_MORCEAUX = 8, 6

#: La section qu'un brief au-dessus d'une cible doit porter.
SECTION_JUSTIFICATION = "Justification de cohésion"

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
    """Un brief valide, que chaque test dégrade sur UN point.

    `justification=n` ajoute la section de cohésion avec `n` lignes non
    vides — ce qu'une livraison au-dessus de la cible doit porter.
    """
    entetes = {
        "resultat_executable": "une livraison sans brief ne peut plus être soumise",
        "source_autoritative": "docs/SOURCE.md",
        "lignes_production_estimees": "120",
        "branches_non_nominales": "4",
        "budget_semantique": "3",
    }
    hors_entete = ("sections", "justification", "surfaces")
    entetes.update({k: v for k, v in surcharges.items()
                    if k not in hors_entete})
    sections = surcharges.get("sections", SECTIONS)
    tete = "\n".join(f"{k}: {v}" for k, v in entetes.items() if v is not None)
    surfaces = surcharges.get("surfaces")
    corps = "\n\n".join(
        f"## {s}\n\n" + (surfaces if s == "Surfaces jumelles" and surfaces
                          else f"du contenu réel pour {s}.")
        for s in sections)
    combien = surcharges.get("justification")
    if combien:
        points = "\n".join(f"point {n} : ce que la cohésion impose."
                            for n in range(combien))
        corps += f"\n\n## {SECTION_JUSTIFICATION}\n\n{points}\n"
    return f"---\n{tete}\n---\n\n# Tranche\n\n{corps}\n"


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
    corps = "\n\n".join(
        f"## {s}\n\ndu contenu réel." if s != "Reprise" else f"## {s}\n"
        for s in SECTIONS)
    texte = _brief().split("---\n\n")[0] + "---\n\n# Tranche\n\n" + corps + "\n"
    _refuse(_depot(tmp_path, texte), "Reprise")


def test_a_brief_without_front_matter_is_refused(tmp_path):
    corps = "\n\n".join(f"## {s}\n\ndu contenu." for s in SECTIONS)
    _refuse(_depot(tmp_path, f"# Tranche\n\n{corps}\n"), "en-tête")


# ============================================================================
# LES PLAFONDS DU DÉCOUPAGE — dépassés, ils NOMMENT la borne
# ============================================================================

# ----------------------------------------------------------------------------
# LES DEUX NIVEAUX DES LIGNES DE PRODUCTION (recalibration du 2026-09-16)
#
# Une cible de planification, puis un refus dur. La bande entre les deux
# n'est pas une tolérance : c'est l'endroit où la livraison doit DIRE
# pourquoi elle ne se coupe pas. Les quatre cas ci-dessous sont les quatre
# preuves exigées — standard, étendue justifiée, étendue muette, hors
# limite. Les plafonds de fichiers, de branches et de morceaux de revue ne
# changent pas : leurs tests, plus bas, sont inchangés.
# ----------------------------------------------------------------------------

def test_a_standard_delivery_at_the_target_needs_no_justification(tmp_path):
    """PREUVE 1 — sous la cible, rien de plus n'est demandé. La cible est
    une borne INCLUSE : un garde qui se déclenche dessus apprend seulement
    à écrire 299."""
    _valide(_depot(tmp_path, _brief(lignes_production_estimees=CIBLE_LIGNES)))


def test_an_extended_delivery_that_justifies_its_cohesion_passes(tmp_path):
    """PREUVE 2 — au-dessus de la cible, une livraison qui s'explique
    passe. Elle n'a jamais été interdite."""
    _valide(_depot(tmp_path, _brief(
        lignes_production_estimees=CIBLE_LIGNES + 80, justification=3)))


def test_an_extended_delivery_without_justification_is_refused(tmp_path):
    """PREUVE 3 — au-dessus de la cible et muette : refus qui NOMME la
    section attendue, sinon on relance en aveugle."""
    repo = _depot(tmp_path, _brief(
        lignes_production_estimees=CIBLE_LIGNES + 80))
    _refuse(repo, SECTION_JUSTIFICATION)


def test_beyond_the_hard_ceiling_the_split_is_no_longer_negotiable(tmp_path):
    """PREUVE 4 — au-delà du refus dur, aucune justification ne rachète :
    la livraison se DÉCOUPE. Sans ce cas, la bande deviendrait sans fond."""
    repo = _depot(tmp_path, _brief(
        lignes_production_estimees=MAX_LIGNES + 1, justification=3))
    _refuse(repo, "lignes_production_estimees")


def test_exactly_the_hard_ceiling_passes_with_its_justification(tmp_path):
    """Le refus dur est lui aussi une borne INCLUSE."""
    _valide(_depot(tmp_path, _brief(lignes_production_estimees=MAX_LIGNES,
                                    justification=3)))


def test_a_justification_too_short_to_carry_three_points_is_refused(tmp_path):
    """Trois points sont exigés — un seul contrat, des preuves
    inséparables, ce qu'une coupe coûterait. « Parce que c'est gros » n'est
    pas une justification : c'est le constat qui l'appelle."""
    repo = _depot(tmp_path, _brief(
        lignes_production_estimees=CIBLE_LIGNES + 80, justification=1))
    _refuse(repo, SECTION_JUSTIFICATION)


def test_the_justification_is_never_required_below_the_target(tmp_path):
    """Une exigence qui se déclencherait partout serait une section de
    plus à remplir sans la lire."""
    _valide(_depot(tmp_path, _brief(
        lignes_production_estimees=CIBLE_LIGNES - 1)))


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
    _write(repo, f"{DOSSIER}/2026-09-08-essai.md", _brief())
    _write(repo, "src/quelque_chose.py", "def f():\n    return 1\n")
    _git(repo, "add", "-A")          # préparé, PAS committé
    _valide(repo)


def test_work_left_unstaged_prevents_any_conclusion(tmp_path):
    """RENVERSÉ LE 2026-09-15. Ce test disait : « ce qui n'est pas préparé
    ne part pas, donc ne se juge pas ». C'est exactement ce qui a rendu un
    faux vert sur « Consommer un accord une seule fois » (#478) : le
    contrôle jugeait un index incomplet. Un fichier non indexé est un
    fichier dont on ne sait pas s'il part — ni vert, ni refus de cadrage :
    une IGNORANCE."""
    repo = _depot_avec_code(tmp_path, _brief(lignes_production_estimees="20"),
                            [("src/petit.py", 5)])
    _write(repo, "src/enorme.py", "".join(f"x = {n}\n" for n in range(500)))
    _ignore(_decide(repo), "non scellée")


def test_a_tracked_file_modified_but_not_staged_prevents_any_conclusion(
        tmp_path):
    repo = _depot_avec_code(tmp_path, _brief(lignes_production_estimees="20"),
                            [("src/petit.py", 5)])
    _write(repo, "src/petit.py", "x = 'modifié, pas indexé'\n")
    _ignore(_decide(repo), "non scellée")


# ============================================================================
# LE LOT TIENT DANS CE QUE LE GATE ACCEPTERA — mesuré AVANT tout ce qui coûte
# ============================================================================

def _douze_fichiers(tmp_path):
    """Brief + `src/quelque_chose.py` + dix notes : douze fichiers."""
    extras = [(f"docs/note{n}.md", f"note {n}\n") for n in range(10)]
    return _depot(tmp_path, _brief(), extras=extras)


def test_twelve_files_pass_the_file_ceiling(tmp_path):
    _valide(_douze_fichiers(tmp_path))


def test_the_observed_defect_a_thirteenth_file_left_out_is_never_green(
        tmp_path):
    """LE DÉFAUT DU 2026-09-15, REPRODUIT. Douze fichiers indexés, un
    treizième écrit mais laissé hors de l'index : l'ancien contrôle jugeait
    l'index seul et rendait VERT, puis le gate QA refusait treize fichiers
    pour douze APRÈS une suite complète de dix-huit minutes. Il ne peut plus
    conclure ; une fois le treizième indexé, il refuse en nommant les deux
    nombres — avant tout test long, toute campagne et tout push."""
    repo = _douze_fichiers(tmp_path)
    _write(repo, "docs/treizieme.md", "treize\n")
    _ignore(_decide(repo), "non scellée")
    _git(repo, "add", "-A")
    _refuse(repo, "13 fichiers modifiés pour un plafond de 12")


def test_more_qa_chunks_than_declared_are_refused_before_any_cost(tmp_path):
    """`budget_semantique` n'était qu'une estimation relue à la clôture. Il
    est désormais comparé aux morceaux que le découpeur du gate produit sur
    ce diff exact."""
    gros = "".join(f"ligne de documentation numéro {n}\n" for n in range(3000))
    repo = _depot(tmp_path, _brief(budget_semantique="1"),
                  extras=[("docs/gros.md", gros)])
    _refuse(repo, "morceaux QA pour 1 déclarés")


# ============================================================================
# UNE FAMILLE DU WORKFLOW NE CHANGE PAS SANS SON DOCUMENT
# ============================================================================

#: Une scène par famille : le fichier touché et le document qui le décrit.
FAMILLES = [
    ("scripts/ci/tranche_brief.py", "docs/LIVRAISON.md"),
    ("scripts/ci/autre.sh", "docs/CI-LIMITS.md"),
    (".github/workflows/tests.yml", "docs/CI-LIMITS.md"),
    ("analysis/qa.py", "docs/LIVRAISON.md"),
    ("deploy/run-qa.sh", "docs/LIVRAISON.md"),
    ("scripts/cloture_livraison.py", "docs/LIVRAISON.md"),
    ("scripts/devbox/oi-dev.sh", "docs/DEVBOX.md"),
]


@pytest.mark.parametrize("touche,document", FAMILLES,
                         ids=[f for f, _ in FAMILLES])
def test_une_famille_touchee_sans_son_document_est_refusee(tmp_path, touche,
                                                           document):
    repo = _depot(tmp_path, _brief(surfaces=f"`{document}` décrit `{touche}`."),
                  extras=[(touche, "x = 1\n")])
    _refuse(repo, f"{touche} → {document}")


def test_un_document_de_famille_non_nomme_est_refuse(tmp_path):
    repo = _depot(tmp_path, _brief(), extras=[
        ("scripts/devbox/oi-dev.sh", "x=1\n"), ("docs/DEVBOX.md", "vrai\n")])
    _refuse(repo, "scripts/devbox/oi-dev.sh → docs/DEVBOX.md")


def test_une_famille_documentee_et_nommee_est_cadree(tmp_path):
    _valide(_depot(tmp_path, _brief(surfaces="`docs/DEVBOX.md` suit."),
                   extras=[("scripts/devbox/oi-dev.sh", "x=1\n"),
                           ("docs/DEVBOX.md", "vrai\n")]))


def test_le_controle_de_cadrage_releve_du_contrat_pas_des_limites(tmp_path):
    """La règle la plus précise décide : le contrôle de cadrage est décrit
    par le contrat, les autres scripts de CI par `CI-LIMITS.md`."""
    _valide(_depot(tmp_path, _brief(surfaces="`docs/LIVRAISON.md` suit."),
                   extras=[("scripts/ci/tranche_brief.py", "x = 1\n"),
                           ("docs/LIVRAISON.md", "vrai\n")]))


def test_un_document_actif_modifie_doit_etre_nomme(tmp_path):
    for n, document in enumerate(("docs/PILOTAGE.md", "CLAUDE.md",
                                  ".claude/skills/preflight/SKILL.md")):
        repo = _depot(tmp_path / str(n), _brief(),
                      extras=[(document, "à jour\n")])
        _refuse(repo, document)
        _valide(_depot(tmp_path / f"{n}-nomme",
                       _brief(surfaces=f"`{document}` suit."),
                       extras=[(document, "à jour\n")]))


# --- le catalogue des mutations, exempté par sa seule région structurelle ---

HARNAIS = "scripts/mutate_execution.py"


def _source_harnais(fichiers=("a.py",), mutations=("m1",), code="return 1"):
    liste = "".join(f'    "{f}",\n' for f in fichiers)
    muts = "".join(f'    {{"what": "{m}"}},\n' for m in mutations)
    return (f"import sys\n\nCARRIED = [\n{liste}]\n\nE = 'e.py'\n\n"
            f"MUTATIONS = [\n{muts}]\n# fin du catalogue\n\n\ndef run():\n"
            f"    {code}\n")


def _depot_harnais(tmp_path, nouveau, surfaces=None, extras=()):
    repo = tmp_path / "depot"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _write(repo, "docs/SOURCE.md", "la spec\n")
    _write(repo, HARNAIS, _source_harnais())
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "livraison")
    _write(repo, HARNAIS, nouveau)
    _write(repo, f"{DOSSIER}/2026-09-08-essai.md", _brief(surfaces=surfaces))
    for chemin, contenu in extras:
        _write(repo, chemin, contenu)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "livraison")
    return repo


def test_une_mutation_ajoutee_au_catalogue_n_exige_pas_devbox(tmp_path):
    """Presque chaque livraison du produit ajoute des mutations et des
    fichiers copiés : exiger `DEVBOX.md` pour elles fabriquerait des diffs
    documentaires vides de sens (arbitrage Vincent 2026-09-17)."""
    _valide(_depot_harnais(tmp_path, _source_harnais(
        fichiers=("a.py", "b.py"), mutations=("m1", "m2"))))


def test_une_ligne_hors_du_catalogue_exige_devbox(tmp_path):
    nouveau = _source_harnais(mutations=("m1", "m2"), code="return 2")
    _refuse(_depot_harnais(tmp_path / "seul", nouveau),
            f"{HARNAIS} → docs/DEVBOX.md")
    _valide(_depot_harnais(tmp_path / "documente", nouveau,
                           surfaces="`docs/DEVBOX.md` suit.",
                           extras=[("docs/DEVBOX.md", "vrai\n")]))


def test_un_catalogue_introuvable_est_une_ignorance(tmp_path):
    """Sans ses bornes, on ne sait pas si le harnais a changé : ni
    exemption, ni refus inventé."""
    nouveau = _source_harnais().replace("CARRIED", "COPIES")
    _ignore(_decide(_depot_harnais(tmp_path, nouveau)), "catalogue")


def test_une_ligne_supprimee_juste_apres_le_catalogue_exige_devbox(tmp_path):
    """Une suppression pure se place ENTRE deux lignes : celle qui suit la
    fin du catalogue est hors de la région."""
    nouveau = _source_harnais().replace("# fin du catalogue\n", "")
    _refuse(_depot_harnais(tmp_path, nouveau), f"{HARNAIS} → docs/DEVBOX.md")
