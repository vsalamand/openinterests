#!/usr/bin/env python3
"""QA — LE GATE DE LIVRAISON. Rien ne merge sans son passage.

Vincent, 2026-08-13, après une journée à sept défauts trouvés EN
PRODUCTION : *« Je pense qu'on a besoin d'un directeur QA pour améliorer
la qualité du code et de la delivery. Tu trouves des problèmes et des
bugs à chaque message. »* Puis, arbitrant la portée : *« Le passage QA
n'est pas un comex. C'est un leader dans l'équipe du CTO, qui est
piloté avec Sonnet, pas Fable. Et il doit faire un gate complet. Rien
ne merge sans passage QA. »*

TROIS CHOSES DANS CETTE PHRASE, ET CHACUNE COMPTE
-------------------------------------------------
1. **Pas un comex.** Un comex donne des avis pondérés par sept mandats ;
   le QA rend un VERDICT sur un diff. Il ne vote pas, il bloque.
2. **Dans l'équipe du CTO.** Le CTO répond avant : « qu'est-ce qui casse
   en silence, par conception ». Le QA répond après : « la preuve que ça
   marche est-elle réelle ou seulement affirmée ». Deux moments, deux
   questions ; le QA est le bras d'exécution du mandat du CTO.
3. **Sonnet, pas Fable.** C'est du volume de chasse aux défauts contre
   une grille écrite, exactement l'argument de la politique modèle du
   2026-08-10 — Sonnet d'abord pour les lentilles de défauts, Fable
   réservé au jugement de frontière.

POURQUOI LA GRILLE EST CELLE-CI ET PAS UNE REVUE DE CODE GÉNÉRIQUE
-----------------------------------------------------------------
`/code-review` existe déjà et n'aurait attrapé qu'un des sept défauts du
13 août. Les six autres partageaient une forme que ce projet paie en
boucle : **ils étaient VERTS partout**. 1192 tests au vert, health_check
à zéro échec, `systemctl status` sur `active (running)`, le cron qui
tire toutes les cinq minutes. Rien n'était faux ; tout était muet.

Les six questions ci-dessous sont donc dérivées des défauts réels, pas
d'une checklist de qualité générale. Chacune porte le nom de son
incident, pour qu'on puisse la contester avec des faits.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

REPO = Path(__file__).resolve().parent.parent

#: Le verdict que le gate lit. Le contrat est strict on purpose : une
#: revue qui rend de la prose ne bloque rien, parce que personne ne sait
#: dire si elle a dit oui.
VERDICT_LINE = "VERDICT:"
PASS, BLOCK = "PASS", "BLOCK"

#: Au-delà, le diff est tronqué — À VOIX HAUTE. Une revue silencieusement
#: amputée rend un verdict sur un artefact partiel en ayant l'air d'avoir
#: tout lu. (Et un diff énorme est ce qui a fait tomber Sonnet en repli
#: sur Fable au premier passage : 3-5x le coût, sans un mot.)
# ABAISSÉ DE 40 000 À 24 000 LE 2026-08-23, après un « GATE INDISPONIBLE »
# en production : un diff de 40 864 caractères produisait un premier
# morceau de ~40 000, et le modèle a consommé la totalité de son budget de
# sortie en raisonnement avant d'écrire un seul mot. Le gate a bloqué —
# sa doctrine, fermer plutôt que passer quand il ne peut pas juger — mais
# il n'avait rien jugé.
#
# LE CHOIX ENTRE LES DEUX REMÈDES QU'IL PROPOSE. Augmenter le budget seul
# achète la place d'écrire un avis sur un morceau qu'on ne peut pas lire
# de près ; réduire le morceau le rend RÉELLEMENT relisible. C'est la même
# logique que le plafond de 12 fichiers de ce gate — « un lot qui mélange
# trop de sujets ne se relit pas ». Les deux bougent quand même : plus de
# morceaux coûtent plus d'appels, chacun doit pouvoir aboutir.
# ABAISSÉ DE 24 000 À 18 000 LE 2026-09-05, après un second « GATE
# INDISPONIBLE » : un morceau de 21 869 caractères, dense de SEPT fichiers
# de logique neuve, a rendu une réponse vide. Il était sous la limite —
# ce n'est donc pas la limite en caractères qui a lâché, c'est la densité :
# le raisonnement se paie sur le même budget que la réponse, et sept
# sujets hétérogènes l'épuisent avant le premier mot.
#
# POURQUOI 18 000 ET PAS 12 000. À 12 000, le plus gros fichier de test du
# lot en cours (15 651 caractères) dépasserait SEUL la limite : on
# multiplierait les appels sans rendre quoi que ce soit plus lisible, et
# on tomberait dans le refus ci-dessous à chaque livraison. À 18 000, ce
# même diff se répartit en trois morceaux de 15 000 à 18 000.
MAX_DIFF_CHARS = 18_000

#: LE PLAFOND DE TAILLE DE LOT, appliqué par le gate lui-même.
#:
#: 2026-08-15, Vincent : *« comment on fait alors si tu ne respectes même
#: pas les règles que nous avons établies ? »* La réponse honnête : une
#: règle que l'agent doit se rappeler ne marche pas. La règle « grouper
#: par thème » existe depuis le 2026-08-07 et a été enfreinte tout le
#: 15 août — quatre décisions produit dans un seul diff, huit tours de
#: revue, chaque correction repoussant la tête de branche.
#:
#: Ce plafond passe le seul test qui compte : **il tourne sans l'agent**.
#: Le gate est sur CI et bloque le merge, donc il ne peut pas être
#: sauté.
#:
#: LA GRANDEUR EST LE NOMBRE DE FICHIERS, pas le nombre de morceaux.
#: Première version : je bornais les morceaux — or `split_diff` découpe
#: par TAILLE, pas par sujet, donc un lot de vingt fichiers courts tenait
#: en un seul morceau et passait. Le garde mesurait une approximation
#: qui ressemblait à la règle : la classe d'erreur exacte que cette
#: journée a produite six fois.
#:
#: Douze fichiers : un changement ciblé en touche trois à huit (module,
#: test, câblage, doc). Au-delà, le lot mélange des sujets, et chaque
#: correction relance la revue entière — huit tours le 2026-08-15.
MAX_FILES = 12

#: LE PLAFOND DE MORCEAUX, appliqué avant le premier appel (mandat
#: 2026-09-08). Au-delà, le gate ne juge pas le contenu : il refuse la
#: FORME. Mesuré sur B2 — 25 morceaux, 16 minutes, plusieurs rounds.
MAX_MORCEAUX = 6

#: LES ARTEFACTS GÉNÉRÉS — plus relus par le modèle, vérifiés MÉCANIQUEMENT
#: par les tests nommés ici. Sur B2, NEUF des 25 morceaux venaient de ce
#: seul fichier (47 % du volume envoyé) pour neuf verdicts « rien à
#: conclure de ce fragment ». Une empreinte sha256 dit ce qu'aucune lecture
#: ne peut dire : l'artefact a-t-il été mesuré sur CE code. L'exclusion
#: reste CONDITIONNELLE — sans garde, il est pire qu'un artefact relu.
ARTEFACTS_MECANIQUES = {
    "docs/machine/MUTATION-EXECUTION.json": (
        "tests/test_execution_core.py",
        ("test_the_mutation_artefact_was_measured_on_this_exact_code",
         "test_every_mutated_file_is_a_measured_file"),
    ),
}

#: Ce que `_anthropic_call` rend quand TOUS les modèles répondent vide.
#: Ce n'est pas un verdict, c'est une panne — et le premier passage sur
#: le diff corrigé est tombé exactement dessus : le raisonnement consomme
#: tout le budget de sortie avant le moindre caractère (incident déjà
#: documenté le 2026-08-02 dans panel.py).
EMPTY_ANSWER = "(empty response from all models)"

#: Budget de sortie du gate. Plus large que les 8000 du panel : une revue
#: qui doit citer fichier et ligne écrit davantage qu'un avis. Monté de
#: 16 000 à 24 000 le 2026-08-23 : le RAISONNEMENT se paie sur ce même
#: budget, donc un plafond calibré sur la longueur de la réponse laisse
#: le modèle rendre VIDE sur un morceau dense — ce qui bloque à juste
#: titre, mais sans avoir rien jugé.
QA_MAX_TOKENS = 24_000

#: LE SEUL modèle du gate. Un tuple d'un élément, pas une liste avec un
#: repli : la politique modèle du 2026-08-13 dit « Sonnet, pas Fable »,
#: et un repli automatique la contourne sans que personne ne décide.
QA_MODEL = "claude-sonnet-5"


class GitFailed(RuntimeError):
    """git n'a pas pu produire le diff. Ce n'est PAS un diff vide."""


QA_PROMPT = (
    "Tu es le DIRECTEUR QA d'OpenInterests, rattaché au CTO. Tu ne votes "
    "pas, tu rends un VERDICT sur un diff : il part en production ou il "
    "ne part pas.\n\n"
    "Ton mandat n'est PAS la revue de code générale (elle existe déjà et "
    "n'attrape pas ce qui nous coûte). Ton mandat est une seule question : "
    "**la preuve que ce changement fonctionne est-elle RÉELLE ou seulement "
    "AFFIRMÉE ?**\n\n"
    "Le 13 août 2026, sept défauts ont été trouvés en production sur ce "
    "projet. Tous étaient VERTS : 1192 tests passants, health_check à zéro "
    "échec, l'unit systemd sur `active (running)`, le cron qui tirait "
    "toutes les cinq minutes. Un daemon a tourné une demi-heure en "
    "écrivant zéro octet. Un agrégateur n'a jamais démarré une seule fois "
    "et l'a écrit dans le log toutes les cinq minutes pendant des heures. "
    "Rien n'était faux ; tout était muet.\n\n"
    "Passe le diff au crible de ces six questions, dans cet ordre :\n\n"
    "1. EFFET, PAS INVOCATION. Chaque composant ajouté ou modifié "
    "prouve-t-il qu'il a PRODUIT quelque chose (un fichier qui grossit, "
    "une ligne récente, un service qui répond), ou seulement qu'il s'est "
    "exécuté ? Un job vert qui n'assère rien regarde un défaut se "
    "produire.\n"
    "2. LE CAS NOMINAL EST-IL LE CAS PERDANT ? Existe-t-il un chemin de "
    "durabilité, d'écriture ou de sortie qui ne soit atteignable QUE par "
    "une branche d'erreur ? (le daemon ne vidait son tampon que sur "
    "déconnexion : la connexion qui tient n'écrivait jamais).\n"
    "3. QUI LIT LA SORTIE ? Si ce changement échoue, où le dit-il, et "
    "est-ce que quelque chose lit cet endroit ? Une erreur écrite dans un "
    "log que personne ne relit n'est pas une alerte.\n"
    "4. EST-CE QUE ÇA ATTEINT LA PRODUCTION ? Une dépendance nouvelle "
    "est-elle installée ? Un processus long est-il redémarré sur le code "
    "neuf ? Une ligne de cron est-elle réellement exécutable ? Le déploiement "
    "prend-il la bonne référence git ?\n"
    "5. VERT PAR ABSENCE. Un test ou un contrôle ajouté peut-il passer en "
    "n'assérant rien — test qui skippe, retour anticipé, dépendance "
    "manquante, assertion sur du texte source plutôt que sur un effet ? "
    "Pour chaque test ajouté, demande-toi : échouerait-il si on retirait "
    "le correctif ?\n"
    "6. SURFACES JUMELLES. Le même fait est-il affiché ou codé à deux "
    "endroits, dont un seul est modifié ici ?\n\n"
    "DEUX CLASSES, ET UNE SEULE BLOQUE.\n"
    "- **BLOCKER** : capital, secret, faux verdict, ordre ou position "
    "indéterminé, récupération impossible, violation de la spécification "
    "gelée. Rien d'autre.\n"
    "- **DETTE** : défaut réel dont tu ne peux pas montrer l'effet sur un "
    "de ces invariants. Elle ne bloque JAMAIS — elle se publie, avec le "
    "comportement concerné, le test qui manque (ou la raison qu'aucun ne "
    "peut exister) et le checkpoint avant lequel elle doit être fermée.\n"
    "- **En cas d'incertitude : BLOCKER.** Un défaut que tu hésites à "
    "classer est un défaut que personne n'a compris.\n\n"
    "FORME DE LA RÉPONSE, impérative :\n"
    "- une ligne par constat : `[BLOCKER]` ou `[DETTE]`, puis "
    "`[Qn] fichier:ligne — le défaut, en une phrase`, puis "
    "`→ ce qu'il faut faire`.\n"
    "- ne signale QUE ce que tu peux montrer dans le diff. Pas de conseil "
    "général, pas de style, pas de « il serait bien de ». Un constat que "
    "tu ne peux pas rattacher à une ligne n'est pas un constat.\n"
    "- si tu ne trouves rien, dis-le en une phrase. Un QA qui invente des "
    "constats pour justifier son passage est pire qu'absent : il apprend "
    "à l'équipe à l'ignorer.\n"
    "- termine OBLIGATOIREMENT par une dernière ligne, seule, exactement "
    "sous cette forme :\n"
    f"  `{VERDICT_LINE} {PASS}` ou `{VERDICT_LINE} {BLOCK}`\n"
    f"- `{BLOCK}` si et seulement si au moins un constat est un "
    f"**BLOCKER**. Une réponse qui contient un `[BLOCKER]` et conclut "
    f"`{PASS}` est une contradiction, et le gate la lit comme un blocage. "
    f"Tout le reste est `{PASS}` avec les DETTES listées — le gate protège "
    "la production, il ne fait pas la police du goût.\n"
    "Réponds en FRANÇAIS."
)


class DiffTooDense(Exception):
    """Une ligne du diff qu'aucun découpage ne peut faire tenir.

    Elle porte le fichier et le numéro de ligne, parce qu'un refus qui ne
    nomme pas ce qui coince oblige à relancer en aveugle.
    """

    def __init__(self, path, line_no, length, budget):
        super().__init__(f"{path}:{line_no} — {length} caractères sur une "
                         f"seule ligne, budget {budget}")
        self.path, self.line_no = path, line_no
        self.length, self.budget = length, budget


def unite_semantique(chemin: str) -> str:
    """L'unité d'une relecture : une production, ses tests directs, les
    documents normatifs homonymes.

    POURQUOI PAS LA TAILLE : elle sépare `probe_pilot.py` de
    `test_probe_pilot.py`, puis pose deux fois « ce test tomberait-il ? » à
    deux lecteurs dont aucun ne voit les deux moitiés — la question 5 de la
    grille, là où elle n'a pas de réponse.
    """
    nom = chemin.rsplit("/", 1)[-1] if chemin else ""
    tige = re.sub(r"\.[A-Za-z0-9]+$", "", nom)
    tige = re.sub(r"^test_", "", tige)
    return (tige or chemin or "").lower()


def _sections(body: str) -> list:
    """Le diff découpé aux frontières de FICHIER, avec le numéro de la
    première ligne de chaque section dans le diff complet.

    Un préambule éventuel reste collé à la première section, exactement
    comme avant : ce n'est pas le moment de changer ce que le relecteur
    voit quand rien ne l'oblige.
    """
    lines = body.splitlines(keepends=True)
    sections, cur, first = [], [], 1
    for n, line in enumerate(lines, 1):
        if line.startswith("diff --git ") and cur:
            sections.append((first, "".join(cur)))
            cur, first = [], n
        cur.append(line)
    if cur:
        sections.append((first, "".join(cur)))
    return sections


def _path_of(section: str) -> str:
    for line in section.splitlines():
        if line.startswith("diff --git "):
            return line.split(" b/")[-1].strip()
    return "(fichier sans en-tête)"


def _blocks_of(first_line: int, section: str) -> list:
    """La section coupée aux frontières de HUNK, en gardant l'en-tête.

    L'en-tête (`diff --git`, `index`, `---`, `+++`) est un bloc comme les
    autres : il est du CONTENU du diff, donc il doit apparaître une fois
    et une seule comme contenu primaire — dans la première partie. Les
    parties suivantes le rappellent en CONTEXTE, ce qui n'est pas la même
    chose et se dit.
    """
    lines = section.splitlines(keepends=True)
    debuts = [i for i, one in enumerate(lines) if one.startswith("@@")]
    tete = debuts[0] if debuts else len(lines)
    blocks = []
    if tete:
        blocks.append((first_line, "".join(lines[:tete])))
    for k, start in enumerate(debuts):
        end = debuts[k + 1] if k + 1 < len(debuts) else len(lines)
        blocks.append((first_line + start, "".join(lines[start:end])))
    return blocks or [(first_line, section)]


def _banner(path, part, total, first_line, last_line, header) -> str:
    """Ce qu'un morceau doit dire de lui-même pour être relisible.

    Chemin, rang, plage de lignes, et le fait qu'il s'agit d'UNE PARTIE
    d'un même fichier. Sans ça, un relecteur juge un fragment en croyant
    juger un fichier — et « il manque la moitié de la fonction » devient
    un constat au lieu d'un artefact du découpage.
    """
    texte = (f"### MORCEAU {part}/{total} DU FICHIER `{path}`\n"
             f"Ce morceau est UNE PARTIE d'un seul et même fichier, dont le "
             f"diff dépasse {MAX_DIFF_CHARS} caractères et a donc été "
             f"découpé pour être relu. Il porte les lignes {first_line} à "
             f"{last_line} du diff complet ; les {total - 1} autres parties "
             f"portent le reste du MÊME fichier.\n")
    if header:
        texte += ("--- EN-TÊTE DU FICHIER, RAPPELÉ POUR CONTEXTE : il a déjà "
                  "été relu au morceau 1 et ne fait PAS partie du contenu de "
                  "celui-ci ---\n" + header +
                  "--- FIN DU CONTEXTE ; le contenu de ce morceau commence "
                  "ici ---\n")
    return texte


def _reserve(path: str, header: str) -> int:
    """Ce que la bannière coûtera, au pire, avant de savoir combien de
    parties il y aura. Réserver au pire évite de recompter en boucle."""
    return len(_banner(path, 99, 99, 9_999_999, 9_999_999, header))


def _cut_by_lines(path, first_line, text, budget) -> list:
    """Le dernier recours : couper un hunk aux frontières de LIGNE.

    On ne coupe jamais À L'INTÉRIEUR d'une ligne — une ligne de diff
    tronquée ne dit plus si elle ajoute ou retire, et un relecteur ne
    peut pas savoir qu'elle a été coupée. Une ligne qui ne tient pas
    seule est donc un refus, pas une troncature.
    """
    morceaux, cur, debut, n = [], "", first_line, first_line
    for line in text.splitlines(keepends=True):
        if len(line) > budget:
            raise DiffTooDense(path, n, len(line), budget)
        if cur and len(cur) + len(line) > budget:
            morceaux.append((debut, n - 1, cur))
            cur, debut = "", n
        cur += line
        n += 1
    if cur:
        morceaux.append((debut, n - 1, cur))
    return morceaux


def _split_one_file(first_line: int, section: str, limit: int) -> list:
    """Un fichier trop gros, découpé À L'INTÉRIEUR de lui-même.

    D'abord aux frontières de hunk, qui sont les coutures naturelles du
    diff ; puis, si un hunk reste trop grand, aux frontières de ligne.
    Rien n'est tronqué et rien n'est perdu : la concaténation des
    contenus primaires rend la section à l'octet près.
    """
    path = _path_of(section)
    blocks = _blocks_of(first_line, section)
    # L'EN-TÊTE N'EXISTE QUE S'IL Y A DES HUNKS. Sans `@@` — un binaire,
    # un renommage pur, un JSON rendu d'un bloc — la section entière est
    # un seul bloc, et la prendre pour un en-tête ferait rappeler tout le
    # fichier en contexte dans chacune de ses parties.
    lignes = section.splitlines(keepends=True)
    premiers = [i for i, one in enumerate(lignes) if one.startswith("@@")]
    header = "".join(lignes[:premiers[0]]) if premiers else ""
    reserve = _reserve(path, header)
    if reserve >= limit // 2:
        # Un en-tête si gros que le rappeler mangerait la moitié du
        # budget ne rend pas service : la bannière nomme déjà le fichier.
        header = ""
        reserve = _reserve(path, "")
    budget = limit - reserve
    if budget <= 0:                      # chemin défensif, pas un chemin réel
        raise DiffTooDense(path, first_line, len(section), limit)

    plats = []
    for debut, texte in blocks:
        if len(texte) > budget:
            plats.extend(_cut_by_lines(path, debut, texte, budget))
        else:
            fin = debut + len(texte.splitlines()) - 1
            plats.append((debut, fin, texte))

    parts, cur, cur_debut, cur_fin = [], "", None, None
    for debut, fin, texte in plats:
        if cur and len(cur) + len(texte) > budget:
            parts.append((cur_debut, cur_fin, cur))
            cur, cur_debut = "", None
        if cur_debut is None:
            cur_debut = debut
        cur, cur_fin = cur + texte, fin
    if cur:
        parts.append((cur_debut, cur_fin, cur))

    total = len(parts)
    return [{"path": path, "part": i, "of": total,
             "first_line": debut, "last_line": fin,
             "context": _banner(path, i, total, debut, fin,
                                header if i > 1 else ""),
             "primary": texte}
            for i, (debut, fin, texte) in enumerate(parts, 1)]


def morceau_text(morceau: dict) -> str:
    """Ce qui part au relecteur : le contexte, puis le contenu primaire."""
    return morceau["context"] + morceau["primary"]


def split_diff(body: str, limit: int = MAX_DIFF_CHARS) -> list:
    """Découpe le diff en morceaux RELUS, jamais tronqués en silence.

    TRONQUER, C'EST LA QUESTION 5 DE LA GRILLE APPLIQUÉE AU GATE
    LUI-MÊME : une revue amputée rend un verdict sur un artefact partiel
    en ayant l'air d'avoir tout lu — vert par absence. On coupe donc sur
    les frontières de FICHIER (`diff --git`) et on relit chaque morceau.

    ET UN FICHIER TROP GROS EST DÉCOUPÉ À L'INTÉRIEUR DE LUI-MÊME.
    La version précédente le laissait partir seul, puis `run_qa` refusait
    de l'envoyer — le gate disait alors « découpez la livraison », un
    remède qui ne s'applique pas quand la taille vient d'UN fichier
    irréductible : un module neuf de cinq cents lignes fait 27 000
    caractères de diff, et aucun découpage de LOT ne le réduit. Le lot
    était bloqué par la forme de son plus gros fichier, pas par son
    contenu.

    Le plafond ne bouge pas et aucun chemin n'est exempté : c'est le
    découpage qui descend d'un cran, aux hunks puis aux lignes.

    Rend une liste de morceaux : `{path, part, of, first_line, last_line,
    context, primary}`. **La concaténation des `primary`, dans l'ordre,
    rend le diff d'origine à l'octet près** — c'est la propriété qui
    garantit qu'aucune ligne n'est perdue, dupliquée ni réordonnée, et un
    test la vérifie sur chacun des cas mesurés.
    """
    if not body.strip():
        return []

    def bloc(sections, path=None):
        """Un morceau, et LA LISTE DES SECTIONS QU'IL PORTE : le rangement
        met dans un même sac des sections non contiguës, donc la
        concaténation des morceaux ne rend plus le diff dans l'ordre. La
        propriété qui compte — rien de perdu, dupliqué ni tronqué — se
        vérifie toujours à l'octet près, sur les sections remises en place.
        """
        texte = "".join(t for _, t in sections)
        return {"path": path, "part": 1, "of": 1,
                "first_line": sections[0][0],
                "last_line": sections[0][0] + len(texte.splitlines()) - 1,
                "context": "", "primary": texte, "sections": list(sections)}

    # 1. LES GROUPES. Une unité, ses tests, ses documents homonymes.
    groupes: dict = {}
    for first_line, section in _sections(body):
        groupes.setdefault(unite_semantique(_path_of(section)),
                           []).append((first_line, section))

    # 2. CHAQUE GROUPE REND SES MORCEAUX ; un fichier seul trop gros
    #    descend aux hunks puis aux lignes, le plafond ne bouge pas.
    atomiques, gros = [], []
    for membres in groupes.values():
        membres.sort()
        texte = "".join(sec for _, sec in membres)
        if len(texte) <= limit:
            atomiques.append(membres)
            continue
        # UN GROUPE QUI NE TIENT PAS A PERDU SON ATOMICITÉ : ses fichiers
        # qui tiennent rejoignent le POOL COMMUN.
        for first_line, section in membres:
            if len(section) > limit:
                for part in _split_one_file(first_line, section, limit):
                    part["sections"] = [(part["first_line"],
                                         part["primary"])]
                    gros.append(part)
            else:
                atomiques.append([(first_line, section)])

    # 3. LES PETITS GROUPES SE RANGENT ENSEMBLE — sans quoi le groupement
    #    AUGMENTE les appels sur une petite livraison (tranche 1 : sept
    #    morceaux sans rangement, cinq avec). Aucun groupe n'est coupé.
    morceaux = gros + _ranger(atomiques, limit, bloc)
    morceaux.sort(key=lambda m: m["first_line"])
    return morceaux


def _ranger(groupes: list, limit: int, bloc) -> list:
    """Premier ajustement décroissant, aucun bloc coupé — l'ordre de git
    laissait des sacs à moitié vides (la tranche 1 y perdait un morceau
    sur quinze caractères).
    """
    def poids(groupe):
        return sum(len(t) for _, t in groupe)

    sacs: list = []
    for groupe in sorted(groupes, key=lambda g: -poids(g)):
        for sac in sacs:
            if poids(sac) + poids(groupe) <= limit:
                sac.extend(groupe)
                break
        else:
            sacs.append(list(groupe))
    rendus = []
    for sac in sacs:
        sac.sort()
        rendus.append(bloc(sac))
    return rendus


def retirer_artefacts(body: str) -> tuple:
    """Le diff SANS les artefacts du registre, et ce qui en a été retiré.
    Ils restent dans le `--stat` et le diff git : plus relus, jamais cachés.
    """
    gardes, exclus = [], []
    for first_line, section in _sections(body):
        chemin = _path_of(section)
        if chemin in ARTEFACTS_MECANIQUES:
            exclus.append((chemin, len(section)))
        else:
            gardes.append(section)
    return "".join(gardes), exclus


def problemes_mecaniques(exclus: list, repo: Path) -> list:
    """Ce qui interdit de retirer un artefact de la revue. Vide = on peut.

    DEUX QUESTIONS, UNE BOUCLE. *Qui le vérifie encore ?* — sans garde, il
    n'est plus confronté à rien et il se cite. *Qu'a-t-il trouvé ?* — une
    survivante est un défaut qui peut revenir sans qu'un test tombe, et
    aucun test du dépôt ne le tenait.
    """
    problemes = []
    for chemin, _taille in exclus:
        module, noms = ARTEFACTS_MECANIQUES[chemin]
        try:
            source = (repo / module).read_text(encoding="utf-8")
        except OSError:
            problemes.append(f"{chemin} : son garde {module} est absent")
            source = ""
        for nom in noms:
            if f"def {nom}(" not in source:
                problemes.append(f"{chemin} : le garde {nom} a disparu de "
                                 f"{module}")
        try:
            publie = json.loads((repo / chemin).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            problemes.append(f"{chemin} illisible ({e}) — un artefact qu'on "
                             "ne relit plus doit au moins se lire")
            continue
        for nommee in publie.get("survivors") or ():
            problemes.append(f"{chemin} : SURVIVANTE déclarée — {nommee}")
        for resultat in publie.get("results") or ():
            if not resultat.get("detected"):
                problemes.append(
                    f"{chemin} : SURVIVANTE (mutation non détectée) — "
                    f"{resultat.get('property')} / {resultat.get('mutation')}")
    return problemes


def usage_du_run(rows: list) -> list:
    """Les champs d'usage que l'API rend déjà, par modèle puis en total :
    on lit le compteur que `panel._anthropic_call` remplit, sans rien
    construire. LES JETONS DE RAISONNEMENT N'ONT PAS DE CHAMP — facturés
    dans `output_tokens` ; une colonne « thinking » à zéro affirmerait
    qu'il n'y en a pas eu.
    """
    if not rows:
        return ["COÛTS : aucun appel modèle sur ce passage."]
    clefs = ("in", "out", "cache_read", "cache_write")
    par_modele: dict = {}
    for row in rows:
        acc = par_modele.setdefault(row.get("model", "?"),
                                    dict.fromkeys(("appels",) + clefs, 0))
        acc["appels"] += 1
        for clef in clefs:
            acc[clef] += int(row.get(clef, 0) or 0)
    total = dict.fromkeys(("appels",) + clefs, 0)
    for acc in par_modele.values():
        for clef in total:
            total[clef] += acc[clef]

    def dire(nom, acc):
        return (f"  {nom} : {acc['appels']} appel(s) · in {acc['in']} · "
                f"out {acc['out']} · cache lu {acc['cache_read']} · "
                f"cache écrit {acc['cache_write']}")
    return (["COÛTS (champs de l'API ; le raisonnement est facturé dans "
             "`out`, sans champ séparé) :"]
            + [dire(m, a) for m, a in sorted(par_modele.items())]
            + [dire("TOTAL DU RUN", total)])


def _cap(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return (text[:limit] + f"\n\n[... TRONQUÉ : {len(text) - limit} "
            "caractères non montrés. Le verdict ne porte que sur ce qui "
            "précède — dis-le explicitement dans ta réponse.]")


def diff_of(base: str = "origin/main", repo: Path = REPO,
            run=subprocess.run, head: str = "HEAD") -> tuple:
    """Le diff soumis au gate. `--stat` d'abord pour que la revue voie la
    FORME du changement avant son contenu — un diff de 2000 lignes sans
    carte se lit comme une suite de fragments.

    `head` est paramétrable parce que la clé API ne vit QUE sur le VPS :
    le gate tourne donc là-bas, sur un arbre dont le HEAD est `main`, et
    doit pouvoir juger la branche qu'on lui désigne (`FETCH_HEAD`).
    """
    # UN ÉCHEC D'OUTILLAGE N'EST PAS UN DIFF VIDE. La première version
    # rendait "" sur returncode != 0, ce qui est indiscernable d'un diff
    # réellement vide — et `run_qa` traite un diff vide comme un PASS.
    # Une base inexistante, un typo dans `--base`, un mauvais dépôt : le
    # gate fail-closed sur l'API et fail-OPEN sur git. Constat du gate
    # sur sa propre livraison, et c'est la classe R-10 exactement.
    def _git(*a):
        r = run(["git", "-C", str(repo), *a], capture_output=True, text=True)
        if r.returncode != 0:
            raise GitFailed(" ".join(a) + " → " + (r.stderr or "").strip())
        return r.stdout
    stat = _git("diff", "--stat", f"{base}...{head}")
    body = _git("diff", f"{base}...{head}")
    log = _git("log", "--format=%s%n%n%b", f"{base}..{head}")
    # CHAQUE SECTION EST PLAFONNÉE, et toute coupe est ANNONCÉE. Une
    # revue silencieusement amputée rend un verdict sur un artefact
    # partiel en ayant l'air d'avoir tout lu — et un brief démesuré est
    # ce qui a fait tomber Sonnet en repli muet sur Fable au premier
    # passage (3-5x le coût, sans un mot).
    # DEUX VALEURS, PAS UNE CHAÎNE À RE-DÉCOUPER. La version précédente
    # rendait tout collé et `run_qa` retrouvait le diff en cherchant
    # « ## Diff » dedans — or la section Intention contient les MESSAGES
    # DE COMMIT, et les messages de ce dépôt citent la sortie du gate.
    # Un commit dont le corps contenait « ## Diff » suivi de deux lignes
    # vides faisait rendre « diff vide — rien à juger » et EXIT 0 sans
    # qu'aucun modèle n'ait rien lu : un contournement du gate, écrit
    # dans un message de commit, qui ressemble à un feu vert.
    intro = (f"## Intention (messages de commit)\n\n{_cap(log, 8_000)}\n\n"
             f"## Forme du changement\n\n{_cap(stat, 8_000)}")
    return intro, body


def verdict_of(text: str) -> str:
    """PASS/BLOCK lu dans la réponse — et BLOCK par défaut.

    UNE RÉPONSE QU'ON NE COMPREND PAS N'EST PAS UN FEU VERT. Le contraire
    (défaut à PASS) transforme chaque panne du modèle, chaque troncature
    et chaque réponse vide en autorisation de merger, ce qui est
    exactement la classe de défaut que ce rôle existe pour fermer.

    UNE LIGNE QUI CONTIENT LES DEUX VERDICTS N'EN REND AUCUN. Le
    parseur remontait depuis la fin ; si le modèle CITAIT la consigne
    (« termine par `VERDICT: PASS` ou `VERDICT: BLOCK` ») au lieu de
    juger, il tombait sur cette ligne, lisait « PASS` ou `VERDICT:
    BLOCK » et rendait PASS sur `startswith`. Fail-open exactement sur
    le cas où le modèle n'a PAS jugé — constat [Q5] du gate sur sa
    propre livraison.
    """
    for line in reversed((text or "").splitlines()):
        s = line.strip().lstrip("`*_ ").rstrip("`*_ ")
        if not s.upper().startswith(VERDICT_LINE):
            continue
        tail = s.upper().split(VERDICT_LINE, 1)[1].strip()
        if BLOCK in tail:
            return BLOCK          # y compris quand PASS y est aussi
        # ET PASS EST UN TOKEN, PAS UN PRÉFIXE. `startswith` rendait vert
        # sur « VERDICT: PASSABLE » et « VERDICT: PASS SOUS RÉSERVE » —
        # un verdict conditionnel n'est pas un feu vert. On tolère une
        # parenthèse (« PASS (aucun constat) ») et rien d'autre.
        bare = re.sub(r"\([^)]*\)", " ", tail)
        return PASS if re.sub(r"[^A-Z]", "", bare) == PASS else BLOCK
    return BLOCK


def _review_one(call, header: str, chunk: str, out) -> str:
    """Le verdict d'UN morceau. BLOCK sur toute anomalie de l'outil.

    LA DISTINCTION QUI MANQUAIT. Le premier passage sur le diff corrigé
    a rendu `BLOCK` alors qu'aucun modèle n'avait rien dit : le
    raisonnement avait mangé tout le budget de sortie. Un opérateur
    lisant ce BLOCK aurait « corrigé » du code que personne n'a jugé.
    Les deux cas bloquent — c'est la bonne politique — mais ils ne
    veulent pas dire la même chose et doivent se lire différemment.
    """
    try:
        text = (call(QA_PROMPT, header + chunk) or "").strip()
    except Exception as e:                      # noqa: BLE001
        out(f"!! GATE INDISPONIBLE ({type(e).__name__}: {e}) — ce n'est "
            "PAS un verdict sur le code.")
        return BLOCK
    if not text or EMPTY_ANSWER in text:
        out("!! GATE INDISPONIBLE : réponse VIDE de tous les modèles — ce "
            "n'est PAS un verdict sur le code. Le raisonnement a consommé "
            "tout le budget de sortie ; réduire MAX_DIFF_CHARS ou "
            "augmenter QA_MAX_TOKENS.")
        return BLOCK
    out(text)
    # UN `[BLOCKER]` SUIVI D'UN `PASS` EST UNE CONTRADICTION, PAS UN VERT :
    # le constat nomme le capital, la dernière ligne laisse passer. La
    # doctrine du gate est déjà « en cas de doute, bloquer ».
    if "[BLOCKER]" in text.upper() and verdict_of(text) == PASS:
        out("\n!! CONTRADICTION : un constat est classé [BLOCKER] et la "
            f"conclusion dit {PASS}. Le gate lit un blocage — en cas "
            "d'incertitude de classification, BLOCKER.")
        return BLOCK
    # QUEL MODÈLE A RÉPONDU. `_anthropic_call` bascule en silence, et ce
    # projet a déjà payé un mois de Fable facturé au tarif Opus par un
    # repli muet. Vincent a tranché « Sonnet, pas Fable » : un repli doit
    # se voir, sinon la décision de coût est annulée par une exception
    # que personne ne lit.
    first = text.splitlines()[0].strip()
    if first.startswith("[") and "sonnet" not in first.lower():
        out(f"\n!! REPLI MODÈLE : {first} a répondu, pas Sonnet. "
            "Coût 3-5x, et la décision « Sonnet, pas Fable » est contournée.")
    return verdict_of(text)


def run_qa(base: str = "origin/main", env: "dict | None" = None,
           call=None, out=print, diff: "str | None" = None,
           head: str = "HEAD", repo: Path = REPO) -> int:
    """0 quand le diff passe le gate, 1 quand il est bloqué."""
    try:
        # `diff` (les tests, un diff déjà en main) est du diff BRUT : il
        # n'a pas d'intro à retrouver.
        intro, raw = ("", diff) if diff is not None \
            else diff_of(base, repo=repo, head=head)
    except GitFailed as e:
        # Fail CLOSED, comme pour l'API : un outillage qui ne répond pas
        # ne peut pas autoriser un merge.
        out(f"QA: git n'a pas pu produire le diff ({e}) — le gate BLOQUE.")
        out(f"{VERDICT_LINE} {BLOCK}")
        return 1
    # LE VIDE SE LIT SUR LA SORTIE BRUTE DE `git diff`, jamais sur la
    # prose assemblée : c'est le seul endroit qu'un message de commit ne
    # peut pas contrefaire.
    if not raw.strip():
        out("QA: diff vide — rien à juger.")
        return 0
    if call is None:
        from panel import _anthropic_call
        # SONNET, ET RIEN D'AUTRE (Vincent, 2026-08-15 : « CE N'EST PAS
        # NORMAL D'UTILISER FABLE »).
        #
        # La version précédente passait `ANTHROPIC_MODELS`, dont Fable est
        # le second. `_anthropic_call` bascule dessus quand Sonnet échoue
        # OU rend une réponse vide — et le 2026-08-15 ça s'est produit à
        # chaque passage de la journée, une dizaine de fois, à 3-5x le
        # prix. La ligne d'alerte le disait ; elle n'empêchait rien.
        #
        # UN GATE QUI NE PEUT PAS JUGER BLOQUE, IL N'ACHÈTE PAS UN AUTRE
        # JUGE. C'est déjà sa doctrine partout ailleurs (verdict
        # illisible, réponse vide, API morte : BLOCK). Payer un modèle
        # cinq fois plus cher pour contourner une panne était la seule
        # exception, et elle annulait une décision de coût de Vincent.
        def call(prompt, brief):
            return _anthropic_call(prompt, brief,
                                   models=(QA_MODEL,),
                                   max_tokens=QA_MAX_TOKENS)
    out(f"# QA — gate de livraison (base {base})\n")

    # LES ARTEFACTS GÉNÉRÉS SORTENT DE LA REVUE, PAS EN SILENCE : ce qui
    # n'est pas envoyé est NOMMÉ avec qui le vérifie, et l'exclusion tombe
    # si ce quelqu'un a disparu.
    relu, exclus = retirer_artefacts(raw)
    if exclus:
        problemes = problemes_mecaniques(exclus, repo)
        if problemes:
            out("QA: un artefact généré est retiré de la revue, mais ce qui "
                "devait le vérifier ne le vérifie plus :")
            for probleme in problemes:
                out(f"  [BLOCKER] {probleme}")
            out(f"{VERDICT_LINE} {BLOCK}")
            return 1
        out("## Non envoyé au modèle — vérifié mécaniquement\n")
        for chemin, taille in exclus:
            module, noms = ARTEFACTS_MECANIQUES[chemin]
            out(f"- `{chemin}` ({taille} caractères) — vérifié par "
                f"{module} : {', '.join(noms)} ; survivantes : aucune.")
        out("")
    if not relu.strip():
        out("QA: la livraison ne contient que des artefacts générés, tous "
            "vérifiés mécaniquement — rien à relire.")
        out(f"{VERDICT_LINE} {PASS}")
        return 0

    # UNE LIGNE QU'AUCUN DÉCOUPAGE NE FAIT TENIR EST UN REFUS, ET IL TOMBE
    # AVANT LE MOINDRE APPEL MODÈLE. On ne tronque pas : une ligne de diff
    # coupée en son milieu ne dit plus si elle ajoute ou retire, et le
    # relecteur n'a aucun moyen de savoir qu'elle a été coupée.
    try:
        chunks = split_diff(relu)
    except DiffTooDense as dense:
        out(f"QA: une ligne seule dépasse ce qu'un morceau peut porter — "
            f"{dense.path}, ligne {dense.line_no} : {dense.length} "
            f"caractères pour un budget de {dense.budget}.")
        out("Aucun découpage ne la fait tenir, et la tronquer ferait juger "
            "une ligne que personne ne peut relire. Le remède est dans le "
            "fichier : couper cette ligne.")
        out(f"{VERDICT_LINE} {BLOCK}")
        return 1
    # LE LOT EST-IL RELISIBLE ? Au-delà du plafond, le gate ne juge pas
    # le contenu : il refuse la FORME. Un lot qui mélange six sujets
    # coûte un tour de revue par sujet, et chaque correction relance
    # tout — c'est ce qui a coûté huit tours le 2026-08-15.
    # COMPTÉ SUR LES DÉBUTS DE LIGNE, comme `split_diff`. `raw.count` sur
    # la chaîne comptait aussi ses occurrences DANS le contenu des
    # fichiers — `qa.py` porte lui-même le littéral `"diff --git "`, donc
    # le gate s'attribuait trois fichiers fantômes et se bloquait sur son
    # propre code source. Il bloquait du bon côté ; il mesurait quand
    # même la mauvaise grandeur, ce qui est la classe d'erreur que ce
    # projet paie en boucle.
    n_files = sum(1 for line in raw.splitlines()
                  if line.startswith("diff --git "))
    if n_files > MAX_FILES:
        out(f"QA: {n_files} fichiers modifiés — au-delà du plafond de "
            f"{MAX_FILES}. Le lot mélange trop de sujets pour être relu.")
        out("Découper en plusieurs livraisons est PLUS RAPIDE que de "
            "corriger un diff dont la taille rend la revue infinie.")
        out(f"{VERDICT_LINE} {BLOCK}")
        return 1
    # LE GARDE DE TAILLE RESTE, ET IL EST DÉSORMAIS UN INVARIANT.
    #
    # `split_diff` garantit qu'aucun morceau ne dépasse le plafond ; si
    # l'un le dépasse quand même, c'est un défaut du découpeur et non une
    # livraison trop grosse. On bloque alors sans appeler : un gate qui
    # envoie ce qu'il sait illisible rend un verdict décoratif. Ce garde
    # n'a plus de raison de tomber — c'est exactement pour ça qu'il reste.
    trop_gros = [m for m in chunks if len(morceau_text(m)) > MAX_DIFF_CHARS]
    if trop_gros:
        out(f"QA: le découpeur a rendu un morceau au-dessus de "
            f"{MAX_DIFF_CHARS} caractères — c'est un défaut du gate, pas "
            "de la livraison.")
        for m in trop_gros:
            out(f"  {m['path'] or '(plusieurs fichiers)'} morceau "
                f"{m['part']}/{m['of']} : {len(morceau_text(m))} caractères")
        out(f"QA: {BLOCK}  (0/{len(chunks)} morceaux PASS)")
        return 1
    # LE PLAFOND DE MORCEAUX TOMBE AVANT LE PREMIER APPEL. Le plafond de
    # fichiers refuse un lot qui mélange trop de SUJETS, celui-ci un lot
    # qui coûte trop de RELECTURES — B2 en payait 25, pour seize minutes.
    if len(chunks) > MAX_MORCEAUX:
        out(f"QA: {len(chunks)} morceaux de revue — au-delà du plafond de "
            f"{MAX_MORCEAUX}. Le lot coûte plus de relectures qu'un passage "
            "n'en porte.")
        out("Découper en plusieurs livraisons est PLUS RAPIDE que de "
            "corriger un diff dont la revue coûte un round par morceau.")
        out(f"{VERDICT_LINE} {BLOCK}")
        return 1
    verdicts, texts = [], []
    for i, chunk in enumerate(chunks, 1):
        # LE RANG DIT AUSSI DE QUOI IL EST LE RANG. « Morceau 3/8 » sur un
        # fichier découpé laisse croire à huit fichiers ; le chemin et la
        # partie i/n du FICHIER sont ce qui permet de lire le constat.
        situe = (f" — `{chunk['path']}`, partie {chunk['part']}/{chunk['of']}"
                 f" du fichier, lignes {chunk['first_line']}"
                 f"–{chunk['last_line']} du diff"
                 if chunk["path"] else "")
        tag = f"\n## Morceau {i}/{len(chunks)}{situe}\n"
        out(tag)
        said = []

        def tee(s, _said=said):
            _said.append(str(s))
            out(s)

        verdicts.append(_review_one(
            call, f"{intro}\n{tag}\n## Diff (ce morceau)\n\n",
            morceau_text(chunk), tee))
        texts.append("\n".join(said))
    v = BLOCK if (not verdicts or BLOCK in verdicts) else PASS
    # LE RÉCAPITULATIF, À LA FIN, PARCE QUE C'EST LÀ QU'ON LIT.
    # Deux passages de suite ont rendu BLOCK avec le morceau fautif
    # enterré au milieu de milliers de lignes : j'ai corrigé ce que je
    # voyais et relancé sans savoir ce qui bloquait. Un verdict dont la
    # raison n'est pas lisible depuis la fin du log est un verdict que
    # personne n'applique — la classe « qui lit la sortie », question 3
    # de sa propre grille, retournée contre le gate.
    if v == BLOCK:
        out("\n=== POURQUOI ÇA BLOQUE ===")
        for i, (vd, txt) in enumerate(zip(verdicts, texts), 1):
            if vd != BLOCK:
                continue
            out(f"\n--- morceau {i}/{len(chunks)} ---")
            # LE CONSTAT ENTIER, pas ses premières lignes. La version
            # précédente ne gardait que les lignes commençant par `[Q`,
            # `→` ou `!!`, donc un constat qui court sur deux phrases
            # était COUPÉ EN PLEIN MILIEU — le gate l'a signalé sur son
            # propre récapitulatif. Un instrument construit pour rendre
            # un blocage lisible qui le rend lisible à moitié est pire
            # qu'absent : on croit avoir tout lu.
            keep, seen_finding = [], False
            for line in txt.splitlines():
                s = line.strip()
                if s.startswith("[Q") or s.startswith("!!"):
                    seen_finding = True
                if seen_finding:
                    keep.append(line.rstrip())
            for line in keep or txt.splitlines():
                out(line.rstrip())
    out(f"\n---\nQA: {v}  ({verdicts.count(PASS)}/{len(verdicts)} morceaux PASS)")
    # L'USAGE DU RUN, LÀ OÙ LE VERDICT SE LIT. On VIDE le compteur, sinon
    # un second passage compterait le premier deux fois.
    try:
        from panel import USAGE
        for ligne in usage_du_run(list(USAGE)):
            out(ligne)
        USAGE.clear()
    except Exception as e:                      # noqa: BLE001
        out(f"COÛTS : compteur illisible ({type(e).__name__}) — le verdict "
            "ci-dessus n'en dépend pas.")
    return 0 if v == PASS else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="origin/main",
                    help="ref to diff against (default origin/main)")
    ap.add_argument("--head", default="HEAD",
                    help="ref under review (default HEAD; the VPS runs "
                         "the gate on FETCH_HEAD because the API key "
                         "lives only there)")
    args = ap.parse_args(argv)
    return run_qa(args.base, dict(os.environ), head=args.head)


if __name__ == "__main__":
    raise SystemExit(main())
