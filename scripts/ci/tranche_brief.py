#!/usr/bin/env python3
"""LE CADRAGE, VÉRIFIÉ PAR UN PROGRAMME — parce qu'une règle que l'agent
doit se rappeler ne marche pas.

Le Skill `tranche` peut être chargé automatiquement, mais cet automatisme
dépend d'une sélection probabiliste sur une conversation dont le contexte
a pu être résumé : il n'est PAS une garantie. Ce script l'est — il tourne
dans la CI, avant toute installation coûteuse, et fait ÉCHOUER le job.

L'unité B2 (PR #438) : 4 396 lignes sur 12 fichiers, 25 morceaux de revue,
21 minutes de suite puis 16 de contrôle qualité, plusieurs rounds
correctifs, et des chemins nominal/erreur/repli découverts APRÈS le push.
Aucune règle n'avait été enfreinte — il n'y en avait pas.

Chaque plafond borne une dépense réelle : les lignes de production bornent
la revue, les branches non nominales les chemins qu'on découvre en
production, le budget sémantique les appels au modèle.

DEUX NIVEAUX, DEPUIS LE 2026-09-16 : une cible normale de planification, et
un refus dur. Sous la cible, rien n'est demandé. Entre les deux, la
livraison porte sa justification de cohésion — elle n'est pas interdite,
elle s'explique. Au-delà du refus dur, elle se DÉCOUPE avant d'être écrite,
et ce n'est pas un défaut de code.

Aucun analyseur d'arguments, aucune lecture de la ligne de commande : un
contrôle redirigeable est contournable sans que le diff le montre. Un test
relit ce fichier pour s'en assurer, donc les deux noms interdits n'y
apparaissent nulle part, pas même dans cette phrase.

Sorties : `0` cadré (chemin du brief sur stdout) · `1` refus (borne ou
section nommée sur stderr) · `2` ignorance. Les deux bloquent, mais `1` dit
« pas cadrée » et `2` « je n'ai pas pu regarder » : rendre `0` sur une
ignorance ferait passer une absence de réponse pour une réponse.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

#: Le dossier des briefs. Les tests en portent une seconde copie, et deux
#: copies qui divergent se voient.
DOSSIER = "docs/tranches"

#: LE REFUS DUR : au-delà, la livraison se DÉCOUPE, sans discussion.
#: Bornes INCLUSES — un garde qui se déclenche sur le cas limite apprend
#: seulement à écrire 449.
PLAFONDS = {
    "lignes_production_estimees": 450,
    "branches_non_nominales": 8,
    "budget_semantique": 6,
}

#: LA GRANDEUR QUI SE MESURE AU LIEU DE SE DÉCLARER. Les deux autres
#: bornent ce que le brief annonce ; celle-ci borne ce que git rend.
LIGNES = "lignes_production_estimees"

#: LA CIBLE NORMALE DE PLANIFICATION (recalibration Vincent 2026-09-16).
#:
#: Entre la cible et le refus dur, la livraison n'est pas interdite : elle
#: doit DIRE pourquoi elle ne se coupe pas. Les seuils viennent des mesures
#: du projet — plusieurs paquets cohérents entre 330 et 365 lignes, puis une
#: marge d'environ 20 %.
#:
#: Les deux autres grandeurs ne sont PAS recalibrées : leur cible vaut leur
#: plafond, donc aucune bande n'existe pour elles. Le plafond de douze
#: fichiers ne bouge pas non plus — il vient de la spécification gelée
#: (`MACHINE-V2.md` §2quater.6) et se lit dans `analysis/qa.py`.
CIBLES = {
    "lignes_production_estimees": 300,
    "branches_non_nominales": 8,
    "budget_semantique": 6,
}

#: LA SECTION QU'UNE LIVRAISON AU-DESSUS D'UNE CIBLE DOIT PORTER. Trois
#: points y sont exigés — un seul contrat cohérent, des preuves
#: inséparables, et la raison pour laquelle une coupe augmenterait les
#: validations ou retarderait le résultat sans réduire le risque — donc au
#: moins trois lignes non vides. Un « parce que c'est gros » n'est pas une
#: justification : c'est le constat qui l'appelle.
SECTION_JUSTIFICATION = "Justification de cohésion"
POINTS_DE_JUSTIFICATION = 3

#: LE GATE QA, LU À SA PLACE — JAMAIS RECOPIÉ. Le plafond de fichiers, le
#: compte des fichiers et le découpage en morceaux sont ceux que le gate
#: applique : ce contrôle les APPELLE. Localisé depuis CE fichier et non
#: depuis le répertoire courant, parce que le contrôle juge aussi des dépôts
#: qui ne portent pas `analysis/` — c'est le gate du dépôt qui porte le
#: script qui fait foi.
GATE = Path(__file__).resolve().parents[2] / "analysis" / "qa.py"

#: CE QUI COMPTE COMME PRODUCTION : un préfixe ET un suffixe exécutable.
#: Un marqueur, une carte JSON ou un document ne sont pas du code.
PREFIXES_PRODUCTION = ("src/", "scripts/", "analysis/", "deploy/")
SUFFIXES_PRODUCTION = (".py", ".sh")

#: Les champs d'en-tête que le brief doit porter, en plus des plafonds.
CHAMPS_TEXTE = ("resultat_executable", "source_autoritative")

#: Les sections du brief. Présence ET contenu exigés : un titre sans corps
#: est un cadrage vert par absence — la question 5 de la grille QA.
SECTIONS = (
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
)

#: UNE FAMILLE DU WORKFLOW NE CHANGE PAS SANS LE DOCUMENT QUI LA DÉCRIT
#: (mandat Vincent 2026-09-17). Lue dans l'ordre : la première règle qui
#: s'applique décide, donc la plus précise vient d'abord. Publiée à
#: l'identique dans `docs/LIVRAISON.md`, « Surfaces jumelles du workflow ».
#: Le contrôle exige que le document change et soit nommé ; il ne juge
#: jamais si sa prose est vraie — c'est le gate QA.
DOCUMENTS_DU_WORKFLOW = (
    ("scripts/ci/tranche_brief.py", "docs/LIVRAISON.md"),
    ("scripts/ci/", "docs/CI-LIMITS.md"),
    (".github/workflows/", "docs/CI-LIMITS.md"),
    ("analysis/qa.py", "docs/LIVRAISON.md"),
    ("deploy/run-qa.sh", "docs/LIVRAISON.md"),
    ("scripts/cloture_livraison.py", "docs/LIVRAISON.md"),
    ("scripts/devbox/", "docs/DEVBOX.md"),
    ("scripts/mutate_execution.py", "docs/DEVBOX.md"),
)

#: Les documents actifs : modifiés, ils sont nommés dans « Surfaces
#: jumelles ». Un préfixe finit par `/`.
DOCUMENTS_ACTIFS = (
    "CLAUDE.md",
    "docs/LIVRAISON.md",
    "docs/CI-LIMITS.md",
    "docs/DEVBOX.md",
    "docs/PILOTAGE.md",
    "docs/README.md",
    ".claude/skills/",
)

#: LE CATALOGUE DU HARNAIS N'EST PAS LE HARNAIS. Presque chaque livraison du
#: produit ajoute des mutations et des fichiers copiés ; exiger `DEVBOX.md`
#: pour elles fabriquerait des diffs documentaires vides (arbitrage Vincent
#: 2026-09-17). La région exemptée va de la première ligne de l'affectation
#: `CATALOGUE_DEBUT` à la dernière de `CATALOGUE_FIN`, lues par analyse
#: syntaxique du fichier indexé : aucun numéro de ligne n'est figé.
HARNAIS = "scripts/mutate_execution.py"
CATALOGUE_DEBUT, CATALOGUE_FIN = "CARRIED", "MUTATIONS"

#: LE CONTRAT SE FERME AVANT LA VALIDATION LONGUE (mandat Vincent
#: 2026-09-17, après « Câbler l'ordre approuvé », #504 : une preuve sur le
#: vrai objet du SDK retirée parce qu'elle exigeait un fichier exclu du
#: merge autonome, et un commit de soumission sans marqueur). Chaque
#: garantie nomme, AVANT toute campagne, sa preuve, son lieu d'exécution,
#: ses fichiers et l'autorité de merge qu'elle exige.
SECTION_GARANTIES = "Garanties et preuves"
MODES_PYTEST = ("suite CI", "étape SDK", "validation historique")
MODE_MACHINE = "machine de développement"
AUTORITES = ("autonome", "Vincent")
NODEID = re.compile(r"tests/[\w./-]+\.py(?:::\w+)+(?:\[[^\]`]*\])?")
#: Ce qu'une preuve de la suite normale ne peut pas porter : la sélection
#: de la CI la désélectionne, ou pytest peut ne pas l'exécuter — `skipif`
#: compris, et les appels `pytest.skip`, `xfail`, `importorskip` dans la
#: preuve : une condition peut la sauter en silence (constats du gate). Un
#: saut INDIRECT, venu d'une fixture extérieure, n'est pas couvert : la
#: preuve finale reste le run réel du mode déclaré.
HORS_SUITE = re.compile(
    r"(?:mark|appel)\.(sdk_contract|historical|skip|skipif|xfail|"
    r"importorskip)\b")
APPELS_DE_SAUT = ("skip", "xfail", "importorskip")
MARQUEUR = "deploy/.qa"
WORKFLOW = ".github/workflows/tests.yml"
MANIFESTE = "tests/HISTORICAL-MANIFEST.json"
GELS = "docs/v5/FREEZE.json"
#: Les exclusions du merge autonome et la décision du marqueur : APPELÉES,
#: jamais recopiées.
CLOTURE = GATE.parents[1] / "scripts" / "cloture_livraison.py"
QA_MARKER = GATE.parents[1] / "scripts" / "ci" / "qa_marker.sh"


class Ignorance(Exception):
    """« Je n'ai pas pu regarder » — jamais « rien à signaler »."""


class Refus(Exception):
    """La livraison n'est pas cadrée ; la raison est dans le message."""


def _git(*argv) -> str:
    try:
        done = subprocess.run(["git", *argv], capture_output=True, text=True)
    except OSError as e:                                  # git absent
        raise Ignorance(f"git injoignable : {e}") from e
    if done.returncode != 0:
        raise Ignorance(f"git {' '.join(argv)} → "
                        f"{(done.stderr or '').strip()}")
    return done.stdout


def scelle() -> None:
    """LA LIVRAISON EST SCELLÉE, OU RIEN NE CONCLUT.

    Le 2026-09-15, ce contrôle a rendu VERT sur « Consommer un accord une
    seule fois » (#478) parce qu'il avait tourné avant l'indexation : il
    juge l'index, et l'index ne portait pas encore ce que le push allait
    emporter. La CI a refusé ensuite, après avoir été payée.

    Un fichier modifié non indexé, ou un fichier non suivi, est un fichier
    dont on ne sait pas s'il part : juger sans lui peut rendre un faux vert,
    juger avec lui juger ce qui ne part pas. Les deux sont une IGNORANCE —
    jamais « valide ». Indexer ou retirer, puis relancer.
    """
    sortie = _git("status", "--porcelain", "--untracked-files=all")
    restes = [ligne[3:] for ligne in sortie.splitlines()
              if len(ligne) > 3 and ligne[1] != " "]
    if restes:
        montres = ", ".join(restes[:5]) + (" …" if len(restes) > 5 else "")
        raise Ignorance(
            f"livraison non scellée — {len(restes)} fichier(s) modifié(s) "
            f"non indexé(s) ou non suivi(s) : {montres}. Ce qui est jugé doit "
            "être exactement ce que le commit emportera : indexer ou retirer, "
            "puis relancer")


def _gate():
    """Le module du gate QA, chargé par son chemin. Illisible = ignorance :
    un plafond qu'on n'a pas pu lire n'est pas un plafond respecté."""
    try:
        spec = importlib.util.spec_from_file_location("qa_du_cadrage", GATE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.fichiers_du_diff, module.MAX_FILES     # noqa: B018
        module.sans_contenus_retires, module.split_diff, module.DiffTooDense
    except (OSError, ImportError, SyntaxError, AttributeError) as e:
        raise Ignorance(f"gate QA illisible ({GATE}) : {e}") from e
    return module


def forme_du_diff(base: str, budget: int) -> None:
    """LE LOT TIENT-IL DANS CE QUE LE GATE ACCEPTERA ? — mesuré avant tout
    ce qui coûte, par le code du gate, sur le diff qu'il recevra.

    Le diff : l'index contre la base de fusion. Scellé et committé, c'est
    exactement `base...tête`, ce que le gate QA découpe sur le VPS. Treize
    fichiers pour douze se voyaient dès le cadrage de #478 ; ils n'ont été
    comptés qu'après dix-huit minutes de suite.
    """
    gate = _gate()
    brut = _git("diff", "--cached", base)
    fichiers = gate.fichiers_du_diff(brut)
    if fichiers > gate.MAX_FILES:
        raise Refus(
            f"{fichiers} fichiers modifiés pour un plafond de "
            f"{gate.MAX_FILES} (analysis/qa.py) — le marqueur et l'artefact "
            "comptent. La livraison se DÉCOUPE avant tout test long, toute "
            "campagne et tout push")
    soumis, _retires = gate.sans_contenus_retires(brut)
    try:
        morceaux = len(gate.split_diff(soumis))
    except gate.DiffTooDense as dense:
        raise Refus(
            f"{dense.path}, ligne {dense.line_no} : {dense.length} caractères "
            f"— aucun morceau du gate ne la porte ({dense.budget}). Couper "
            "cette ligne") from None
    if morceaux > budget:
        raise Refus(
            f"{morceaux} morceaux QA pour {budget} déclarés "
            "(`budget_semantique`) — mesurés par le découpeur du gate sur ce "
            "diff exact. Refaire le cadrage : recalibrer dans le plafond, ou "
            "découper")


def briefs_de_la_livraison() -> tuple:
    """La base de comparaison, et les briefs AJOUTÉS OU MODIFIÉS.

    Les deux sortent ENSEMBLE : la mesure des lignes se fait sur la même
    base, et deux calculs de la même base peuvent diverger.

    LUS DANS LE DIFF, PAS CHERCHÉS DANS L'ARBRE : un brief déjà mergé reste
    sur le disque, et un `glob` ferait cadrer toutes les livraisons
    suivantes par la première. La comparaison porte sur la BRANCHE ENTIÈRE,
    donc un brief posé au premier commit d'une branche de cinq compte."""
    try:
        _git("rev-parse", "--git-dir")
    except Ignorance as e:
        # Le message de git est en anglais : le mot « dépôt » est écrit ici
        # pour qu'un lecteur le trouve dans un journal francophone.
        raise Ignorance(f"pas de dépôt git lisible ici — {e}") from e
    base = _git("merge-base", "refs/remotes/origin/main", "HEAD").strip()
    if not base:
        raise Ignorance("aucune base de comparaison avec origin/main")
    scelle()
    # `--cached` : la base contre l'INDEX. Après un `git add` c'est ce qui
    # sera soumis, après un commit c'est la tête — le préflight (avant le
    # commit) et le job CI (après) lisent donc la même chose.
    sortie = _git("diff", "--cached", "--no-renames", "--name-status", base)
    trouves = []
    for ligne in sortie.splitlines():
        if not ligne.strip():
            continue
        parts = ligne.split("\t")
        if len(parts) < 2:
            raise Ignorance(f"ligne de diff illisible : {ligne!r}")
        statut, chemin = parts[0], parts[1]
        if not chemin.startswith(f"{DOSSIER}/") or not chemin.endswith(".md"):
            continue
        # Une SUPPRESSION ne cadre rien ; `--no-renames` rend un renommage
        # en D + A, et le A compte.
        if statut[:1] in ("A", "M"):
            trouves.append(chemin)
    return base, sorted(trouves)


def _region_du_catalogue() -> tuple:
    """Les lignes (première, dernière) du catalogue dans le harnais INDEXÉ."""
    try:
        arbre = ast.parse(_git("show", f":{HARNAIS}"))
    except SyntaxError as e:
        raise Ignorance(f"{HARNAIS} indexé illisible, catalogue inconnu — "
                        f"{e}") from e
    bornes = {n.targets[0].id: n for n in arbre.body
              if isinstance(n, ast.Assign) and len(n.targets) == 1
              and isinstance(n.targets[0], ast.Name)}
    if CATALOGUE_DEBUT not in bornes or CATALOGUE_FIN not in bornes:
        raise Ignorance(f"{HARNAIS} : catalogue introuvable — `"
                        f"{CATALOGUE_DEBUT}` ou `{CATALOGUE_FIN}` manque, "
                        "donc personne ne sait si le harnais a changé")
    return (bornes[CATALOGUE_DEBUT].lineno,
            bornes[CATALOGUE_FIN].end_lineno)


def _catalogue_seul(base: str) -> bool:
    """Chaque ligne modifiée du harnais tombe-t-elle dans le catalogue ?"""
    debut, fin = _region_du_catalogue()
    for ligne in _git("diff", "--cached", "-U0", "--no-renames", base, "--",
                      HARNAIS).splitlines():
        if not ligne.startswith("@@"):
            continue
        trouve = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", ligne)
        if trouve is None:
            raise Ignorance(f"{HARNAIS} : en-tête de diff illisible {ligne!r}")
        premiere, compte = int(trouve.group(1)), int(trouve.group(2) or 1)
        # Une suppression pure (compte 0) se place ENTRE deux lignes.
        derniere = premiere + max(compte, 1) - 1 + (compte == 0)
        if premiere < debut or derniere > fin:
            return False
    return True


def documents_du_workflow(base: str, surfaces: str) -> None:
    """Chaque famille touchée a son document modifié et nommé ; chaque
    document actif modifié est nommé dans « Surfaces jumelles »."""
    statuts = {}
    for ligne in _git("diff", "--cached", "--no-renames", "--name-status",
                      base).splitlines():
        parts = ligne.split("\t")
        if len(parts) >= 2:
            statuts[parts[1]] = parts[0][:1]
    manquants = []
    for chemin, statut in sorted(statuts.items()):
        regle = next(((famille, document)
                      for famille, document in DOCUMENTS_DU_WORKFLOW
                      if chemin == famille or (famille.endswith("/")
                                               and chemin.startswith(famille))),
                     None)
        if regle is None:
            continue
        if chemin == HARNAIS and statut == "M" and _catalogue_seul(base):
            continue
        document = regle[1]
        if document not in statuts or document not in surfaces:
            manquants.append(f"{chemin} → {document}")
    if manquants:
        raise Refus(
            "famille du workflow modifiée sans son document : "
            f"{'; '.join(manquants)}. Mettre le document à jour dans la même "
            "livraison et écrire son chemin dans « Surfaces jumelles »")
    muets = [chemin for chemin in sorted(statuts)
             if any(chemin == actif or (actif.endswith("/")
                                        and chemin.startswith(actif))
                    for actif in DOCUMENTS_ACTIFS)
             and chemin not in surfaces]
    if muets:
        raise Refus(
            f"document actif modifié sans être nommé : {', '.join(muets)}. "
            "Écrire son chemin dans « Surfaces jumelles »")


def _lire(objet: str):
    """Le contenu d'un objet git (`:chemin` indexé, `base:chemin`), ou None."""
    done = subprocess.run(["git", "show", objet], capture_output=True,
                          text=True)
    return done.stdout if done.returncode == 0 else None


def base_et_marqueur(declaree: str, base: str) -> None:
    """La base déclarée est celle qui est intégrée ; la soumission modifie
    le marqueur. AVANT le commit seulement, `origin/main` rafraîchi doit
    être cette base : après, une avancée de `main` ne rougit rien."""
    if declaree != base:
        raise Refus(f"`base_integree` = {declaree} ; la base réellement "
                    f"intégrée est {base}. Redéclarer après intégration")
    en_attente = _git("diff", "--cached", "--name-only", "HEAD").split()
    if en_attente:
        main = _git("rev-parse", "refs/remotes/origin/main").strip()
        if main != base:
            raise Refus(f"origin/main ({main[:12]}) n'est pas intégré : "
                        "`git fetch origin main`, l'intégrer, redéclarer "
                        "`base_integree`, puis sceller")
        if MARQUEUR not in en_attente:
            raise Refus(f"la soumission préparée ne modifie pas {MARQUEUR} "
                        "— le commit de soumission doit le porter")
        return
    done = subprocess.run(["bash", str(QA_MARKER)], capture_output=True,
                          text=True)
    if done.returncode != 0:
        raise Ignorance(f"qa_marker.sh : {done.stderr.strip()}")
    if done.stdout.strip() != "qa_requested=true":
        raise Refus(f"le commit de soumission ne modifie pas {MARQUEUR} "
                    "(`qa_marker.sh` rend false) — le poser DANS ce commit")


def _garanties(corps: str) -> list:
    lignes = corps.splitlines()
    try:
        debut = lignes.index(f"## {SECTION_GARANTIES}")
    except ValueError:
        raise Refus(f"section absente — « {SECTION_GARANTIES} » : chaque "
                    "garantie centrale nomme sa preuve avant la campagne") \
            from None
    garanties = []
    for ligne in (l.strip() for l in lignes[debut + 1:]):
        if ligne.startswith("## "):
            break
        if ligne.startswith("### "):
            garanties.append({"titre": ligne[4:]})
        elif garanties and ligne.startswith("- ") and ":" in ligne:
            cle, valeur = ligne[2:].split(":", 1)
            garanties[-1][cle.strip().lower()] = valeur.strip()
    if not garanties:
        raise Refus(f"« {SECTION_GARANTIES} » ne porte aucune garantie")
    return garanties


def _pytestmark(corps: list) -> list:
    return [ast.unparse(n) for n in corps if isinstance(n, ast.Assign)
            and any("pytestmark" in ast.unparse(c) for c in n.targets)]


def _noeud(source: str, chemin: list):
    """La fonction de test désignée, et ce qui peut la sauter : les
    `pytestmark` de chaque niveau (module, classe, fonction), les
    décorateurs, et les appels de saut dans son corps."""
    corps, noeud = ast.parse(source).body, None
    marques = _pytestmark(corps)
    for nom in chemin:
        noeud = next((n for n in corps if isinstance(
            n, (ast.FunctionDef, ast.ClassDef)) and n.name == nom), None)
        if noeud is None:
            return None, ""
        marques += [ast.unparse(d) for d in noeud.decorator_list]
        corps = noeud.body
        marques += _pytestmark(corps)
    for appel in ast.walk(noeud):
        if isinstance(appel, ast.Call):
            nom = ast.unparse(appel.func).rsplit(".", 1)[-1]
            if nom in APPELS_DE_SAUT:
                marques.append(f"appel.{nom}")
    return noeud, " ".join(marques)


def _preuve_pytest(base: str, nom: str, mode: str, g: dict,
                   fichiers: list) -> None:
    preuve = g.get("preuve", "")
    ids = NODEID.findall(preuve)
    if not ids or re.sub(r"[`\s,;]|\bet\b", "", NODEID.sub("", preuve)):
        raise Refus(f"« {nom} » : preuve {preuve!r} — des nodeids pytest "
                    "entre accents graves, et rien d'autre")
    # MÊME RÈGLE QUE POUR LES GELS : un manifeste illisible n'est pas
    # « aucun test historique » (constat du gate, deuxième soumission).
    try:
        historiques = dict(json.loads(_lire(f":{MANIFESTE}") or "")[
            "historical"])
    except (ValueError, KeyError, TypeError):
        raise Ignorance(f"{MANIFESTE} illisible dans le contenu scellé : le "
                        "manifeste historique, donc le mode d'exécution, "
                        "est inconnu") from None
    for ident in ids:
        fichier, *chemin = ident.split("[")[0].split("::")
        try:
            noeud, marques = _noeud(_lire(f":{fichier}") or "", chemin)
        except SyntaxError:
            noeud = None
        if noeud is None:
            raise Refus(f"« {nom} » : preuve {ident} introuvable dans le "
                        "contenu scellé — une preuve nécessaire ne se retire "
                        "ni ne se reporte")
        cite = re.compile(re.escape(ident) + r"(?![\w\[])")
        if mode == "étape SDK":
            if not cite.search(_lire(f":{WORKFLOW}") or ""):
                raise Refus(f"« {nom} » : {ident} n'est pas nommée dans "
                            f"l'étape SDK de {WORKFLOW}")
            if (not cite.search(_lire(f"{base}:{WORKFLOW}") or "")
                    and WORKFLOW not in fichiers):
                raise Refus(f"« {nom} » : la nommer exige {WORKFLOW}, à "
                            "déclarer dans ses fichiers")
        elif mode == "validation historique":
            if fichier not in historiques:
                raise Refus(f"« {nom} » : {fichier} n'est pas dans la "
                            f"validation historique ({MANIFESTE})")
        elif fichier in historiques or HORS_SUITE.search(marques):
            raise Refus(f"« {nom} » : {ident} n'est pas exécutée par la "
                        "suite CI (désélectionnée, sautée ou attendue en "
                        "échec)")


def _preuve_machine(nom: str, g: dict) -> None:
    objet = g.get("artefact") or g.get("scénario")
    commande = re.fullmatch(r"`([^`]+)`", g.get("commande", ""))
    if not (objet and commande and g.get("attendu")):
        raise Refus(f"« {nom} » : une preuve de {MODE_MACHINE} nomme un "
                    "artefact ou un scénario, sa commande entre accents "
                    "graves et son résultat attendu")
    artefact = re.fullmatch(r"`([^`]+)`", g.get("artefact", ""))
    if g.get("artefact") and not (artefact and _lire(f":{artefact[1]}")
                                  is not None):
        raise Refus(f"« {nom} » : artefact {g['artefact']} absent du "
                    "contenu scellé")
    if not any(_lire(f":{jeton}") is not None
               for jeton in re.findall(r"[\w.-]*/[\w./-]+", commande[1])):
        raise Refus(f"« {nom} » : la commande {commande[1]!r} ne nomme "
                    "aucun fichier du dépôt")


def garanties_et_preuves(base: str, corps: str) -> None:
    spec = importlib.util.spec_from_file_location("cloture", CLOTURE)
    if spec is None or not CLOTURE.is_file():
        raise Ignorance(f"{CLOTURE} introuvable : exclusions inconnues")
    cloture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cloture)
    # UN MANIFESTE DE GEL ILLISIBLE N'EST PAS « AUCUN GEL » : il rendrait
    # toute spécification gelée autonome sans rien dire (constat du gate).
    try:
        geles = list(json.loads(_lire(f"{base}:{GELS}") or "")["sha256"])
    except (ValueError, KeyError, TypeError):
        raise Ignorance(f"{GELS} illisible à la base {base[:12]} : les "
                        "gels, donc les exclusions, sont inconnus") from None
    for g in _garanties(corps):
        nom, autorite = g["titre"], g.get("autorité", "")
        fichiers = re.findall(r"`([^`]+)`", g.get("fichiers", ""))
        if autorite not in AUTORITES:
            raise Refus(f"« {nom} » : autorité {autorite!r} — `autonome` ou "
                        "`Vincent`, nommée avant la campagne")
        absents = [f for f in fichiers if _lire(f":{f}") is None]
        if not fichiers or absents:
            raise Refus(f"« {nom} » : fichiers nécessaires absents du "
                        f"contenu scellé ou non déclarés {absents}")
        mode = g.get("exécution", "")
        if mode in MODES_PYTEST:
            _preuve_pytest(base, nom, mode, g, fichiers)
        elif mode == MODE_MACHINE:
            _preuve_machine(nom, g)
        else:
            raise Refus(f"« {nom} » : exécution {mode!r} — l'une de "
                        f"{MODES_PYTEST + (MODE_MACHINE,)}")
        exclus = cloture.exclusions(fichiers, geles)
        if exclus and autorite != "Vincent":
            raise Refus(f"« {nom} » exige {', '.join(exclus)}, exclu du "
                        "merge autonome : l'autorité est Vincent, nommée "
                        "avant la campagne — la preuve ne se retire pas")


def est_production(chemin: str) -> bool:
    return (chemin.startswith(PREFIXES_PRODUCTION)
            and chemin.endswith(SUFFIXES_PRODUCTION))


def lignes_de_production(base: str) -> int:
    """Les lignes de production RÉELLEMENT ajoutées. Un plafond
    auto-déclaré ne borne rien — celui qui écrit le brief écrit aussi le
    chiffre. Les suppressions ne comptent pas : retirer trois cents lignes
    n'est pas une relecture lourde, c'est le contraire."""
    total = 0
    for ligne in _git("diff", "--cached", "--numstat", "--no-renames",
                      base).splitlines():
        parts = ligne.split("\t")
        # `-` en colonne d'ajouts : fichier binaire, aucune ligne à relire.
        if len(parts) < 3 or parts[0] == "-":
            continue
        if est_production(parts[2]):
            total += int(parts[0])
    return total


def _entete(texte: str) -> dict:
    """L'en-tête `clef: valeur` entre deux lignes `---`, analysé sans
    YAML : ce contrôle tourne AVANT toute installation, et un refus qui
    coûte le prix d'un succès n'est pas un refus rapide."""
    lignes = texte.splitlines()
    if not lignes or lignes[0].strip() != "---":
        raise Refus("le brief n'a pas d'en-tête — il doit commencer par "
                    "une ligne `---`")
    champs = {}
    for n, ligne in enumerate(lignes[1:], 2):
        if ligne.strip() == "---":
            return champs
        if not ligne.strip():
            continue
        if ":" not in ligne:
            raise Refus(f"en-tête : ligne {n} sans `clef: valeur` — "
                        f"{ligne!r}")
        clef, valeur = ligne.split(":", 1)
        champs[clef.strip()] = valeur.strip()
    raise Refus("l'en-tête n'est jamais refermé par une ligne `---`")


def _corps(texte: str) -> str:
    """Ce qui suit la deuxième ligne `---`, découpé LIGNE À LIGNE : un
    corps de brief contient tirets et tableaux, où une recherche de
    sous-chaîne trouve des frontières qui n'en sont pas."""
    lignes = texte.splitlines()
    fermetures = [n for n, l in enumerate(lignes) if l.strip() == "---"]
    if len(fermetures) < 2:
        return ""
    return "\n".join(lignes[fermetures[1] + 1:])


def valider(chemin: str, texte: str, base: str) -> None:
    champs = _entete(texte)

    for clef in CHAMPS_TEXTE:
        valeur = champs.get(clef, "")
        if not valeur:
            raise Refus(f"{chemin} : `{clef}` absent ou vide")
    # UN RÉSULTAT EXÉCUTABLE, PAS DEUX. « Une livraison = un résultat » se
    # mesure ici : deux phrases liées par « et » ne se détectent pas, deux
    # LIGNES si — la forme que prend une liste déguisée en champ.
    if "\n" in champs["resultat_executable"]:
        raise Refus(f"{chemin} : `resultat_executable` tient sur une seule "
                    "ligne — deux lignes sont deux résultats")
    # UNE SOURCE ABSENTE EST PIRE QU'AUCUNE SOURCE : le brief a l'air
    # sourcé, et personne ne rouvre un point déjà « tranché ».
    if not Path(champs["source_autoritative"]).is_file():
        raise Refus(f"{chemin} : `source_autoritative` = "
                    f"{champs['source_autoritative']!r} n'existe pas dans "
                    "l'arbre")

    if not re.fullmatch(r"[0-9a-f]{40}", champs.get("base_integree", "")):
        raise Refus(f"{chemin} : `base_integree` — le SHA complet de "
                    "l'origin/main rafraîchi et intégré avant scellement")
    if not champs.get("fichiers_declares", "").isdigit():
        raise Refus(f"{chemin} : `fichiers_declares` — l'entier du nombre "
                    "de fichiers de la livraison")

    au_dessus = []
    for clef, plafond in PLAFONDS.items():
        brut = champs.get(clef)
        if brut is None or brut == "":
            raise Refus(f"{chemin} : `{clef}` absent — un plafond qu'on ne "
                        "déclare pas ne borne rien")
        try:
            valeur = int(brut)
        except ValueError:
            raise Refus(f"{chemin} : `{clef}` = {brut!r} n'est pas un "
                        "entier") from None
        if valeur < 0 or valeur > plafond:
            raise Refus(f"{chemin} : `{clef}` = {valeur} sort de [0, "
                        f"{plafond}] — cette livraison se DÉCOUPE, elle ne "
                        "se corrige pas")
        if clef != LIGNES and valeur > CIBLES[clef]:
            au_dessus.append((f"`{clef}`", valeur, CIBLES[clef]))

    # LA MESURE BORNE ; LA DÉCLARATION PUBLIE (décision Vincent 2026-09-17,
    # après l'audit des livraisons #485 → #511). Refuser l'ÉCART entre le
    # chiffre déclaré et les lignes ajoutées faisait RÉÉCRIRE le chiffre —
    # neuf briefs sur vingt-cinq — jusqu'à ce qu'il ne soit plus qu'une
    # copie de la mesure. Le brief garde donc son estimation, et ne la
    # défend plus : ce qui est borné est ce que git rend, une grandeur que
    # celui qui écrit le brief ne choisit pas. Le refus dur sur le chiffre
    # DÉCLARÉ reste, plus haut : un brief qui planifie au-delà se découpe
    # avant que le code existe, quand couper coûte une minute.
    mesure = lignes_de_production(base)
    if mesure > PLAFONDS[LIGNES]:
        raise Refus(
            f"{chemin} : {mesure} lignes de production ajoutées pour un "
            f"refus dur de {PLAFONDS[LIGNES]}. Cette livraison se DÉCOUPE, "
            "et elle se découpe AVANT d'être écrite : c'est un défaut de "
            "cadrage, pas de code.")
    if mesure > CIBLES[LIGNES]:
        au_dessus.append(("lignes de production mesurées", mesure,
                          CIBLES[LIGNES]))

    corps = _corps(texte)
    # Le contenu d'une section : ce qui la suit jusqu'au prochain titre.
    blocs, courante = {}, None
    for ligne in corps.splitlines():
        titre = ligne.strip()
        if titre.startswith("## "):
            courante = titre[3:].strip()
            blocs.setdefault(courante, [])
        elif titre.startswith("#"):
            courante = None
        elif courante is not None and titre:
            blocs[courante].append(titre)
    for section in SECTIONS:
        if section not in blocs:
            raise Refus(f"{chemin} : section absente — « {section} »")
        if not blocs[section]:
            raise Refus(f"{chemin} : section vide — « {section} » : un titre "
                        "sans contenu est un cadrage vert par absence")

    # AU-DESSUS DE LA CIBLE, LA LIVRAISON S'EXPLIQUE — elle n'est pas
    # interdite. Le refus dur a déjà eu lieu plus haut ; ici, on exige que
    # le brief porte le raisonnement qu'un relecteur devra pouvoir contester.
    if au_dessus:
        noms = ", ".join(f"{nom} = {valeur} pour une cible de {cible}"
                         for nom, valeur, cible in au_dessus)
        justification = blocs.get(SECTION_JUSTIFICATION)
        if justification is None:
            raise Refus(
                f"{chemin} : {noms} — au-dessus de la cible, le brief doit "
                f"porter une section « {SECTION_JUSTIFICATION} ». Une "
                "livraison plus grosse que la cible n'est pas refusée : elle "
                "doit dire pourquoi elle ne se coupe pas")
        if len(justification) < POINTS_DE_JUSTIFICATION:
            raise Refus(
                f"{chemin} : « {SECTION_JUSTIFICATION} » tient en "
                f"{len(justification)} ligne(s) pour "
                f"{POINTS_DE_JUSTIFICATION} points exigés — un seul contrat "
                "cohérent, des preuves inséparables, et ce qu'une coupe "
                "coûterait en validations ou en délai sans réduire le risque")

    garanties_et_preuves(base, corps)
    documents_du_workflow(base, "\n".join(blocs["Surfaces jumelles"]))
    forme_du_diff(base, int(champs["budget_semantique"]))
    inventaire = _git("diff", "--cached", "--no-renames", "--name-only",
                      base).split()
    if len(inventaire) != int(champs["fichiers_declares"]):
        raise Refus(f"{chemin} : `fichiers_declares` = "
                    f"{champs['fichiers_declares']}, {len(inventaire)} "
                    f"fichiers dans le diff scellé : {', '.join(inventaire)}")
    base_et_marqueur(champs["base_integree"], base)
    return mesure


def main() -> int:
    try:
        base, briefs = briefs_de_la_livraison()
        if not briefs:
            raise Refus(
                f"aucun brief de tranche. Un brief valide sous {DOSSIER}/ "
                "est la condition d'une soumission : sans lui, la CI "
                "coûteuse juge un travail que personne n'a cadré. Invoquer "
                "le Skill `tranche`.")
        if len(briefs) > 1:
            raise Refus(
                f"{len(briefs)} briefs dans cette livraison "
                f"({', '.join(briefs)}) — une livraison porte UN résultat "
                "exécutable, donc un seul brief.")
        chemin = briefs[0]
        try:
            texte = Path(chemin).read_text(encoding="utf-8")
        except OSError as e:
            raise Ignorance(f"{chemin} annoncé, illisible : {e}") from e
        mesure = valider(chemin, texte, base)
    except Refus as r:
        print(f"tranche_brief: REFUS — {r}", file=sys.stderr)
        return 1
    except Ignorance as i:
        print(f"tranche_brief: je n'ai pas pu regarder — {i}",
              file=sys.stderr)
        return 2
    print(f"tranche_brief={chemin}")
    print(f"lignes_production_mesurees={mesure}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
