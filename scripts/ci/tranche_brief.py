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
production, le budget sémantique les appels au modèle. Un dépassement est
une livraison à DÉCOUPER avant d'être écrite, pas un défaut de code.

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

import re
import subprocess
import sys
from pathlib import Path

#: Le dossier des briefs. Les tests en portent une seconde copie, et deux
#: copies qui divergent se voient.
DOSSIER = "docs/tranches"

#: Les plafonds du découpage (mandat 2026-09-08). Bornes INCLUSES : un
#: garde qui se déclenche sur le cas limite apprend à écrire 299.
PLAFONDS = {
    "lignes_production_estimees": 300,
    "branches_non_nominales": 8,
    "budget_semantique": 6,
}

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
        # CE QUI CADRE UNE LIVRAISON EST UN BRIEF **AJOUTÉ**. Un brief
        # MODIFIÉ est une correction, ou la clôture d'un brief déjà mergé
        # remplie après coup — jamais un second résultat. Compter les deux
        # faisait refuser toute livraison qui remplit une clôture : le
        # mécanisme de mesure bloquait celui qu'il mesure.
        if statut[:1] == "A":
            trouves.append(chemin)
    return base, sorted(trouves)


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


#: La section qui nomme les tests d'effet, et la forme d'un chemin de test.
SECTION_EFFETS = "Tests d'effet attendus"
_CHEMIN_TEST = re.compile(r"tests/[A-Za-z0-9_/]+\.py(?:::([A-Za-z0-9_]+))?")

#: CE QUI RESSEMBLE À UN SECRET, ET RIEN D'AUTRE. Ce dépôt est plein
#: d'empreintes sha256 : un garde qu'on débranche ne garde rien.
_SECRETS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{12,}"),
    re.compile(r"(?i)(secret|token|password|passwd|api[_-]?key)"
               r"\s*[:=]\s*['\"]?[A-Za-z0-9/+_\-]{16,}"),
)


def tests_deffet(lignes: list, repo: Path) -> list:
    """Ce qui manque parmi les tests que le brief NOMME. Vide = tous là.

    UN BRIEF QUI PROMET UN TEST ABSENT PROMET DU VIDE, et la FONCTION
    compte autant que le fichier : ne vérifier que le fichier laisserait
    passer un test renommé. Ce contrôle établit que le test EXISTE ; que
    pytest le COLLECTE est établi par le job `tests` sur le même SHA —
    le prouver ici exigerait pytest avant toute installation.
    """
    manquants, vu = [], False
    for correspondance in _CHEMIN_TEST.finditer("\n".join(lignes)):
        vu = True
        chemin = correspondance.group(0).split("::")[0]
        fonction = correspondance.group(1)
        cible = repo / chemin
        if not cible.is_file():
            manquants.append(f"{chemin} n'existe pas")
            continue
        pourquoi = fonction and _qa().fonction_vivante(
            cible.read_text(encoding="utf-8"), fonction)
        if pourquoi:
            manquants.append(f"{fonction} : {pourquoi} ({chemin})")
    if not vu:
        raise Refus(f"aucun test d'effet nommé sous « {SECTION_EFFETS} » — "
                    "une section de prose sans un seul chemin de test est "
                    "un contrôle vert par absence")
    return manquants


def secrets_dans(corps_du_diff: str) -> list:
    """Les lignes AJOUTÉES qui portent une forme de secret."""
    return [ligne[:80] for ligne in corps_du_diff.splitlines()
            if ligne.startswith("+") and not ligne.startswith("+++")
            and any(motif.search(ligne) for motif in _SECRETS)]


def morceaux_reels(corps_du_diff: str) -> int:
    """Les morceaux que le gate paierait, comptés PAR LE GATE : un second
    découpeur divergerait le jour où l'un des deux bouge."""
    qa = _qa()
    return len(qa.split_diff(qa.retirer_artefacts(corps_du_diff)[0]))


def _qa():
    """LE GATE EST LA SEULE IMPLÉMENTATION. Découpage des morceaux comme
    lecture d'une fonction de garde : le préflight l'importe au lieu d'en
    écrire une seconde qui divergerait."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analysis"))
    import qa                                          # noqa: E402
    return qa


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

    # La mesure vient après les plafonds déclarés : un dépassement de forme
    # se répare en DÉCOUPANT, pas en rédigeant.
    declare = int(champs["lignes_production_estimees"])
    mesure = lignes_de_production(base)
    if mesure > declare:
        raise Refus(
            f"{chemin} : {mesure} lignes de production ajoutées pour "
            f"{declare} déclarées. Le brief est le contrat de la "
            "livraison, pas son résumé : la tranche se DÉCOUPE ou le "
            "cadrage se refait — le chiffre ne se remonte jamais après "
            "avoir écrit le code.")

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
    # LE PRÉFLIGHT TOMBE AVANT LE PUSH : un cycle se perd APRÈS, et ces
    # trois contrôles sont les seuls qui l'évitent encore.
    manquants = tests_deffet(blocs[SECTION_EFFETS], Path("."))
    if manquants:
        raise Refus(f"{chemin} : tests d'effet introuvables — "
                    + " · ".join(manquants))
    corps_du_diff = _git("diff", "--cached", "--no-renames", base)
    fuites = secrets_dans(corps_du_diff)
    if fuites:
        raise Refus(f"{chemin} : forme de secret — " + " · ".join(fuites))
    reels, budget = morceaux_reels(corps_du_diff), \
        int(champs["budget_semantique"])
    if reels > budget:
        raise Refus(f"{chemin} : {reels} morceaux de revue réels pour un "
                    f"`budget_semantique` de {budget} — le découpeur du "
                    "gate a compté, la déclaration ne décide pas")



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
        valider(chemin, texte, base)
    except Refus as r:
        print(f"tranche_brief: REFUS — {r}", file=sys.stderr)
        return 1
    except Ignorance as i:
        print(f"tranche_brief: je n'ai pas pu regarder — {i}",
              file=sys.stderr)
        return 2
    print(f"tranche_brief={chemin}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
