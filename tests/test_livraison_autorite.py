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


# ============================================================================
# LES DOCUMENTS DU WORKFLOW DISENT CE QUE LE DÉPÔT FAIT
# ============================================================================

import ast
import json

CI = REPO / ".github" / "workflows" / "tests.yml"
DEVBOX = REPO / "docs" / "DEVBOX.md"
PILOTAGE = REPO / "docs" / "PILOTAGE.md"
CARTE = REPO / "docs" / "README.md"
PREFLIGHT = REPO / ".claude" / "skills" / "preflight" / "SKILL.md"


@pytest.mark.parametrize("chemin", [PREFLIGHT, DEVBOX],
                         ids=["preflight", "DEVBOX"])
def test_la_commande_de_suite_citee_est_celle_de_la_ci(chemin):
    """La suite n'est définie qu'à un endroit exécutable : l'étape « Run the
    suite » de `tests.yml`. Le préflight jouait `-m "not historical"` et un
    Playwright non épinglé : sur le Mac, sans le SDK, il faisait échouer les
    deux tests du contrat du SDK que la CI désélectionne."""
    ci = _lire(CI)
    selection = re.search(r'-m "([^"$]+)\$SANS_RENDU"', ci).group(1)
    version = re.search(r'AVEC_RENDU="--with playwright==([\d.]+)"',
                        ci).group(1)
    texte = _lire(chemin)
    assert ".github/workflows/tests.yml" in texte
    assert set(re.findall(r'-m "([^"]+)"', texte)) == {selection}
    assert set(re.findall(r"--with playwright\S*", texte)) == {
        f"--with playwright=={version}"}


def test_les_familles_de_reprise_publiees_sont_celles_du_harnais():
    """Une famille ajoutée au harnais et absente de la procédure fait
    refuser une reprise sans que l'opérateur sache ce qu'il a changé."""
    arbre = ast.parse(_lire(REPO / "scripts" / "mutate_execution.py"))
    identite = next(n for n in arbre.body if isinstance(n, ast.FunctionDef)
                    and n.name == "identite")
    familles = next(n.value for n in ast.walk(identite)
                    if isinstance(n, ast.Assign)
                    and getattr(n.targets[0], "id", "") == "familles")
    appliquees = [k.value for k in familles.keys]
    phrase = re.search(r"six familles[^:]*:(.*?)\.\s", _lire(DEVBOX),
                       re.S | re.I).group(1)
    assert re.findall(r"`(\w+)`", phrase) == appliquees


def test_la_memoire_projet_ne_porte_aucun_etat_volatil():
    """Un quota « attendu le 2026-09-01 » et « 95 échecs » lus le 17 : un
    état daté dans le fichier lu à chaque session se périme sans bruit.
    L'état vit dans `docs/PILOTAGE.md` ; la machine distante y est nommée."""
    memoire = _lire(MEMOIRE)
    assert re.search(r"\d+\s+échecs", memoire) is None
    assert "attendu le" not in memoire
    assert "docs/DEVBOX.md" in memoire


@pytest.mark.parametrize("chemin", [
    MEMOIRE, REPO / "README.md", CARTE, PILOTAGE,
    REPO / "docs" / "CHATGPT-HANDOFF.md"],
    ids=lambda c: c.relative_to(REPO).as_posix())
def test_etat_n_est_cite_que_comme_photographie_historique(chemin):
    """`PILOTAGE.md` est le seul état courant (Vincent, 2026-09-17).
    `MACHINE-V2.md` (gelé) et `VPS-INVENTAIRE.md` (constat daté) citent
    aussi `ETAT.md` sans le présenter comme courant : hors de ce test."""
    texte = _lire(chemin)
    for trouve in re.finditer(r"ETAT\.md", texte):
        voisinage = texte[max(0, trouve.start() - 150):trouve.end() + 150]
        assert "histori" in voisinage.lower(), voisinage
    tete = "\n".join(_lire(REPO / "docs" / "ETAT.md").splitlines()[:12])
    assert "historique" in tete and "PILOTAGE.md" in tete


def test_le_pilotage_pointe_vers_chaque_capacite_du_workflow():
    """Merge autonome et clôture, machine distante, reprise exacte : le
    point unique les ignorait après leur merge."""
    pilotage = _lire(PILOTAGE)
    for source in ("docs/LIVRAISON.md", "scripts/cloture_livraison.py",
                   "docs/DEVBOX.md", "scripts/mutate_execution.py"):
        assert source in pilotage, source


def test_la_carte_des_docs_est_complete():
    """Chaque entrée de `docs/` est classée — un fichier absent de la carte
    n'est ni vivant ni mort pour qui la lit — et le compte des chemins gelés
    est celui du manifeste de gel."""
    carte = _lire(CARTE)
    motifs = re.findall(r"`([\w.-]+)\*`", carte)
    for entree in (REPO / "docs").iterdir():
        nom = entree.name + ("/" if entree.is_dir() else "")
        if nom != "README.md":
            assert nom in carte or any(nom.startswith(m) for m in motifs), nom
    gel = json.loads(_lire(REPO / "docs" / "v5" / "FREEZE.json"))["sha256"]
    nombres = {"six": 6, "sept": 7, "huit": 8}
    annonces = re.findall(r"(\d+|six|sept|huit) chemins", carte, re.I)
    assert annonces
    assert {int(a) if a.isdigit() else nombres[a.lower()]
            for a in annonces} == {len(gel)}


def test_la_correspondance_publiee_est_celle_que_le_controle_applique():
    """Une famille ajoutée au contrôle et absente du contrat refuse sans que
    personne sache pourquoi ; publiée et non appliquée, elle ne garde rien."""
    section = _lire(CONTRAT).split("### Surfaces jumelles du workflow",
                                   1)[1].split("\n## ", 1)[0]
    publiee = re.findall(r"^\|\s*`([^`]+)`\s*\|\s*`([^`]+)`\s*\|",
                         section, re.MULTILINE)
    actifs = re.findall(r"^- `([^`]+)`", section, re.MULTILINE)
    module = _controle()
    assert tuple(publiee) == module.DOCUMENTS_DU_WORKFLOW
    assert tuple(actifs) == module.DOCUMENTS_ACTIFS


def test_les_bornes_du_catalogue_existent_dans_le_harnais():
    """L'exemption du catalogue lit deux affectations par leur nom : un
    renommage ferait refuser, par ignorance, toute livraison du produit."""
    module = _controle()
    arbre = ast.parse(_lire(REPO / "scripts" / "mutate_execution.py"))
    noms = [n.targets[0].id for n in arbre.body if isinstance(n, ast.Assign)
            and isinstance(n.targets[0], ast.Name)]
    for borne in (module.CATALOGUE_DEBUT, module.CATALOGUE_FIN):
        assert noms.count(borne) == 1, borne


def test_le_gabarit_du_brief_porte_ce_que_le_controle_exige():
    """Un champ exigé par le contrôle et absent du gabarit fait refuser le
    premier brief qui le suit à la lettre — le coût d'un round."""
    gabarit = _lire(REPO / ".claude" / "skills" / "tranche" / "SKILL.md")
    gabarit = gabarit.split("```markdown", 1)[1].split("\n```", 1)[0]
    module = _controle()
    entete = gabarit.split("---")[1]
    cles = re.findall(r"^(\w+):", entete, re.MULTILINE)
    assert set(cles) == (set(module.PLAFONDS) | set(module.CHAMPS_TEXTE)
                         | {"base_integree", "fichiers_declares"})
    titres = re.findall(r"^## (.+)$", gabarit, re.MULTILINE)
    assert titres == list(module.SECTIONS) + [module.SECTION_GARANTIES]
    for mode in module.MODES_PYTEST + (module.MODE_MACHINE,):
        assert mode in gabarit, mode
    for autorite in module.AUTORITES:
        assert autorite in gabarit, autorite
