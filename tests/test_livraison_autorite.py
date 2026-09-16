"""UNE SEULE AUTORITÉ DE LIVRAISON, ET PAS DEUX.

`docs/LIVRAISON.md` porte les RÈGLES, `CLAUDE.md` le renvoi et le
déclenchement des Skills, les Skills les ÉTAPES. Le Skill `ship` a porté
les trois pendant un mois ; c'est ce qui a laissé `--with playwright`
absent d'une des deux commandes documentées pendant dix-neuf tests de
rendu silencieusement sautés.

Ce sont des tests de COHÉRENCE, pas de contenu : ils comparent deux
surfaces qui doivent dire la même chose, ou vérifient qu'une chose n'est
dite qu'à un seul endroit. « Le fichier contient la phrase X » casserait à
la première reformulation légitime sans rien attester.
"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CONTRAT = REPO / "docs" / "LIVRAISON.md"
MEMOIRE = REPO / "CLAUDE.md"
SKILLS = sorted((REPO / ".claude" / "skills").glob("*/SKILL.md"))
TROIS = ("tranche", "preflight", "checkpoint")


def _lire(chemin: Path) -> str:
    return chemin.read_text(encoding="utf-8")


def _controle():
    """Le module du contrôle de cadrage, chargé par son chemin."""
    script = REPO / "scripts" / "ci" / "tranche_brief.py"
    spec = importlib.util.spec_from_file_location("tranche_brief", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _plafonds_appliques() -> dict:
    """Le refus dur que la CI applique vraiment."""
    return dict(_controle().PLAFONDS)


def _cibles_appliquees() -> dict:
    """La cible de planification que la CI applique vraiment."""
    return dict(_controle().CIBLES)


def _publies() -> tuple:
    """Cibles et refus durs annoncés, lus dans le tableau du contrat.

    Deux colonnes de chiffres depuis la recalibration du 2026-09-16 : la
    cible, puis le refus dur.
    """
    lignes = re.findall(r"^\|\s*`(\w+)`\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|",
                        _lire(CONTRAT), re.MULTILINE)
    return ({c: int(cible) for c, cible, _ in lignes},
            {c: int(dur) for c, _, dur in lignes})


def _plafonds_publies() -> dict:
    return _publies()[1]


def _cibles_publiees() -> dict:
    return _publies()[0]


# ============================================================================
# L'AUTORITÉ EST UNIQUE
# ============================================================================

def test_le_skill_ship_n_existe_plus():
    """Il a été neutralisé le 2026-09-08 et gardé « une livraison de
    plus ». Un fichier de 281 lignes marqué « ne pas utiliser » reste une
    deuxième réponse à toute question de livraison."""
    assert not (REPO / ".claude" / "skills" / "ship").exists()
    assert [c.parent.name for c in SKILLS] == sorted(TROIS)


@pytest.mark.parametrize("skill", SKILLS, ids=lambda c: c.parent.name)
def test_chaque_skill_renvoie_au_contrat(skill):
    """Une étape sans son autorité se relit comme une règle."""
    assert "docs/LIVRAISON.md" in _lire(skill)


def test_la_memoire_projet_renvoie_au_contrat_et_nomme_les_trois_skills():
    """CLAUDE.md est le seul fichier lu à chaque session. S'il ne nomme ni
    le contrat ni les Skills, aucun des deux n'est déclenché."""
    memoire = _lire(MEMOIRE)
    assert "docs/LIVRAISON.md" in memoire
    for nom in TROIS:
        assert f"`{nom}`" in memoire, nom



def test_la_carte_des_docs_recense_le_contrat():
    """Un fichier absent de la carte de `docs/` est un fichier que
    personne ne trouve — et `docs/README.md` est ce que `CLAUDE.md`
    désigne pour se situer. L'autorité de livraison n'y figurait pas."""
    carte = _lire(REPO / "docs" / "README.md")
    assert "LIVRAISON.md" in carte

# ============================================================================
# CHAQUE FAIT N'EST TENU QU'À UN SEUL ENDROIT
# ============================================================================

def test_les_plafonds_publies_sont_ceux_que_la_ci_applique():
    """LA SURFACE JUMELLE LA PLUS CHÈRE : un contrat qui annonce un
    plafond que le script n'applique pas fait découper des livraisons pour
    rien, ou en laisse passer de trop grosses."""
    assert _plafonds_publies() == _plafonds_appliques()


def test_les_cibles_publiees_sont_celles_que_la_ci_applique():
    """LA CIBLE N'EST PAS UN CONSEIL : c'est elle qui déclenche l'exigence
    de justification. Publiée autrement qu'appliquée, elle ferait écrire
    des justifications pour rien — ou n'en ferait écrire aucune là où le
    contrat en promet une."""
    assert _cibles_publiees() == _cibles_appliquees()


@pytest.mark.parametrize("skill", SKILLS, ids=lambda c: c.parent.name)
def test_aucun_skill_ne_recopie_un_plafond_chiffre(skill):
    """Un troisième exemplaire des chiffres — après le contrat et le
    script — serait celui que personne ne penserait à mettre à jour."""
    texte = _lire(skill)
    paires = (list(_plafonds_appliques().items())
              + list(_cibles_appliquees().items()))
    for clef, valeur in paires:
        assert re.search(rf"{clef}\s*:?\s*<?\s*entier\s*≤\s*\d", texte) is None
        assert f"≤ {valeur}" not in texte, f"{skill.parent.name} : {clef}"


def test_le_declenchement_des_skills_n_est_ecrit_qu_une_fois():
    """Quand s'invoquer, et lequel jamais tout seul : c'est CLAUDE.md.
    Le contrat y renvoie au lieu de le redire."""
    memoire, contrat = _lire(MEMOIRE), _lire(CONTRAT)
    for marque in ("automatique autorisée", "manuelle seulement"):
        assert marque in memoire, marque
        assert marque not in contrat, marque
    assert "CLAUDE.md" in contrat


# ============================================================================
# LA PROCÉDURE D'ATTENTE A CHANGÉ — PARTOUT
# ============================================================================

@pytest.mark.parametrize(
    "chemin", [CONTRAT, MEMOIRE] + SKILLS,
    ids=lambda c: c.parent.name if c.name == "SKILL.md" else c.name)
def test_aucun_document_ne_prescrit_plus_await_run(chemin):
    """Il a rendu un ÉCHEC sur un run encore actif. Un faux rouge fait
    corriger du code qui n'a rien. Le script reste dans l'arbre avec ses
    tests ; aucun document ne l'ordonne plus comme la procédure.

    La mention du contrat est un CONSTAT, pas une prescription : c'est la
    ligne de commande qui est interdite, pas le nom du fichier.
    """
    assert re.search(r"(bash|sh)\s+scripts/ci/await_run\.sh",
                     _lire(chemin)) is None


# ============================================================================
# LA RÈGLE DE MERGE : PUBLIÉE COMME APPLIQUÉE, ÉCRITE UNE SEULE FOIS
# ============================================================================

def _cloture():
    script = REPO / "scripts" / "cloture_livraison.py"
    spec = importlib.util.spec_from_file_location("cloture_livraison", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_les_exclusions_publiees_sont_celles_que_le_programme_applique():
    """Une exclusion annoncée et non appliquée laisse merger ce que la
    règle interdit ; appliquée et non annoncée, elle refuse sans que
    personne sache pourquoi."""
    contrat = _lire(CONTRAT)
    section = contrat.split("### Ce qu'un merge autonome ne touche jamais",
                            1)[1].split("\n### ", 1)[0]
    publiees = set(re.findall(r"^- `([^`]+)`", section, re.MULTILINE))
    module = _cloture()
    assert publiees == set(module.PREFIXES_EXCLUS) | set(module.CHEMINS_EXCLUS)
    assert f"`{module.MARQUEUR}`" in section
    for etiquette in module.ETIQUETTES_BLOQUANTES + (module.ETIQUETTE_DEMANDE,):
        assert f"`{etiquette}`" in contrat, etiquette


@pytest.mark.parametrize(
    "chemin", [MEMOIRE] + SKILLS,
    ids=lambda c: c.parent.name if c.name == "SKILL.md" else c.name)
def test_la_regle_de_merge_n_est_ecrite_que_dans_le_contrat(chemin):
    """« Aucun auto-merge » est resté dans CLAUDE.md et dans le préflight
    pendant que le contrat portait une exception : trois réponses à la même
    question. Les autres surfaces renvoient au contrat, sans redire."""
    texte = _lire(chemin)
    assert "auto-merge" not in texte
    assert "--match-head-commit" not in texte
    if chemin == MEMOIRE or chemin.parent.name == "preflight":
        assert "Merger seul" in texte
