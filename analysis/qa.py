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
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

REPO = Path(__file__).resolve().parent.parent

#: Le verdict que le gate lit. Le contrat est strict on purpose : une
#: revue qui rend de la prose ne bloque rien, parce que personne ne sait
#: dire si elle a dit oui.
VERDICT_LINE = "VERDICT:"
PASS, BLOCK = "PASS", "BLOCK"

#: CE QU'UN MORCEAU A RENDU — cinq issues, et deux seulement sont des
#: verdicts (2026-09-13). Deux BLOCK réels (#460, #461) n'en étaient pas :
#: le relecteur avait écrit qu'il attendait les autres morceaux, sans ligne
#: `VERDICT`. Les trois issues non jugées ne sont pas vertes, et elles ne
#: sont pas un BLOCK sur le code non plus : elles n'appellent pas la même
#: action.
PASS_VALIDE, BLOCK_VALIDE = "PASS valide", "BLOCK valide"
ABSTENTION = "abstention"          # une réponse, sans ligne VERDICT
MAL_FORME = "verdict mal formé"    # une ligne VERDICT, ni PASS ni BLOCK exact
PANNE_API = "panne API"            # aucune réponse : exception ou vide
INCOMPLETS = (ABSTENTION, MAL_FORME, PANNE_API)

#: Les trois sorties : chaque morceau PASS valide, au moins un BLOCK valide,
#: un jugement incomplet. 1 et 2 ne sont jamais verts.
SORTIE_PASS, SORTIE_BLOCK, SORTIE_INCOMPLET = 0, 1, 2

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

#: LE PLAFOND DE DOUZE FICHIERS EST RETIRÉ (réforme du modèle opérationnel,
#: décision Vincent 2026-09-21) : la cohérence fonctionnelle et la capacité de
#: relecture remplacent le comptage mécanique. Le gate, devenu un outil à la
#: demande, reste borné par la taille de chaque morceau (`MAX_DIFF_CHARS`).

#: L'ARTEFACT GÉNÉRÉ DONT LE CONTENU NE PART PAS AU MODÈLE (mandat Vincent,
#: 2026-09-13). UN CHEMIN, PAS UN MOTIF NI UNE LISTE : un homonyme ailleurs
#: part en entier.
#:
#: Soixante-huit mille caractères de sortie de campagne coûtaient quatre
#: morceaux pour relire ce que la suite vérifie déjà mécaniquement —
#: mesuré sur ce code exact, ensemble mesuré égal à l'ensemble muté
#: (`tests/test_execution_core.py`). Retiré du CORPS seulement : son chemin
#: reste dans la forme du changement.
ARTEFACT_GENERE = "docs/machine/MUTATION-EXECUTION.json"

#: LE MARQUEUR DE SOUMISSION, RETIRÉ PAR LE MÊME MÉCANISME (2026-09-13). Un
#: horodatage n'a rien à juger, et le relecteur l'a dit deux fois en
#: s'abstenant — ce que le gate comptait comme un BLOCK.
MARQUEUR_QA = "deploy/.qa"

#: LES SEULS CONTENUS QUI NE PARTENT PAS AU MODÈLE : deux chemins exacts, un
#: seul mécanisme d'en-tête. Leur chemin reste dans la forme du changement.
CONTENUS_RETIRES = (ARTEFACT_GENERE, MARQUEUR_QA)
RAISONS_DU_RETRAIT = {
    ARTEFACT_GENERE: "artefact généré, vérifié mécaniquement par la suite",
    MARQUEUR_QA: "marqueur de soumission, un horodatage sans rien à juger",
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

#: TROIS APPELS AU PLUS EN VOL, DANS LE MÊME PROCESSUS.
#:
#: Mesuré sur les trois derniers passages : 8 min 19 s, 10 min 21 s et
#: 9 min 16 s pour cinq à six morceaux — ~100 s par morceau, entièrement
#: passées à ATTENDRE. Le séquentiel n'était pas une nécessité, seulement
#: la forme de la boucle.
#:
#: TROIS, ET PAS PLUS : un seul job tourne sur le VPS, et acheter du
#: parallélisme avec une charge que ce serveur n'a pas déplacerait le coût
#: au lieu de le supprimer. Ce qui ne bouge pas : les morceaux, le modèle,
#: les prompts, les budgets, le nombre d'appels, les jetons, l'ordre de
#: restitution et le verdict de chaque morceau.
QA_PARALLELE = 3

#: LE SEUL modèle du gate. Un tuple d'un élément, pas une liste avec un
#: repli : la politique modèle du 2026-08-13 dit « Sonnet, pas Fable »,
#: et un repli automatique la contourne sans que personne ne décide.
QA_MODEL = "claude-sonnet-5"

#: Au-delà de ce budget de sortie, le SDK exige le streaming. 8 000 était le
#: chemin non streamé du panel v4 ; le gate, à 24 000, streame — comme avant.
STREAM_ABOVE_TOKENS = 8_000


def _anthropic_call(prompt: str, brief: str, *, client=None,
                    models: tuple = (QA_MODEL,),
                    max_tokens: int = QA_MAX_TOKENS) -> str:
    """L'APPEL MODÈLE DU GATE, autonome depuis le 2026-09-21.

    Il vivait dans `analysis/panel.py`, le panel du produit éditorial v4,
    parti au tag `legacy-v4-2026-09-21`. Même contrat : le prompt en
    système (cacheable), le morceau en message, la réponse préfixée du
    modèle qui a répondu, un vide imprimé et jamais avalé, une exception
    relevée après le dernier modèle. Aucun compteur de coût : le gate compte
    ses appels lui-même (`QA-APPELS`).
    """
    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    last = None
    for model in models:
        try:
            kw = dict(
                model=model, max_tokens=max_tokens,
                system=[{"type": "text", "text": prompt,
                         "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": brief}],
            )
            if max_tokens > STREAM_ABOVE_TOKENS and hasattr(
                    client.messages, "stream"):
                with client.messages.stream(**kw) as stream:
                    resp = stream.get_final_message()
            else:
                resp = client.messages.create(**kw)
            text = "".join(b.text for b in resp.content
                           if getattr(b, "type", "") == "text").strip()
            if text:
                return f"[{model}]\n{text}"
            print(f"!! {model} a répondu VIDE (raisonnement au-delà du "
                  f"budget de {max_tokens} jetons)")
        except Exception as e:  # noqa: BLE001 — le dernier modèle relève
            print(f"!! {model} a échoué ({type(e).__name__}: "
                  f"{str(e)[:160]})")
            last = e
    if last:
        raise last
    return EMPTY_ANSWER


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
    "FORME DE LA RÉPONSE, impérative :\n"
    "- une ligne par constat : `[Qn] fichier:ligne — le défaut, en une "
    "phrase` puis `→ ce qu'il faut faire`.\n"
    "- ne signale QUE ce que tu peux montrer dans le diff. Pas de conseil "
    "général, pas de style, pas de « il serait bien de ». Un constat que "
    "tu ne peux pas rattacher à une ligne n'est pas un constat.\n"
    "- si tu ne trouves rien, dis-le en une phrase. Un QA qui invente des "
    "constats pour justifier son passage est pire qu'absent : il apprend "
    "à l'équipe à l'ignorer.\n"
    "- termine OBLIGATOIREMENT par une dernière ligne, seule, exactement "
    "sous cette forme :\n"
    f"  `{VERDICT_LINE} {PASS}` ou `{VERDICT_LINE} {BLOCK}`\n"
    f"- `{BLOCK}` uniquement si au moins un constat ferait PERDRE DES "
    "DONNÉES, casserait la production, ou laisserait un défaut invisible "
    f"(vert alors qu'il est cassé). Tout le reste est `{PASS}` avec les "
    "constats listés — le gate protège la production, il ne fait pas la "
    "police du goût.\n"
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


def sans_contenus_retires(body: str) -> tuple:
    """Le corps soumis au modèle, et les chemins dont le contenu en est retiré.

    Seule une section dont l'en-tête nomme EXACTEMENT l'un des
    `CONTENUS_RETIRES` des DEUX côtés part ; les autres sont rendues à
    l'octet près, dans leur ordre. Un en-tête qui ne correspond pas
    exactement — renommage, préambule collé, homonyme — laisse la section
    au modèle : dans le doute, on montre.
    """
    entetes = {f"diff --git a/{p} b/{p}\n": p for p in CONTENUS_RETIRES}
    gardees, retires = [], []
    for _first, section in _sections(body):
        chemin = next((p for e, p in entetes.items()
                       if section.startswith(e)), None)
        if chemin is None:
            gardees.append(section)
        else:
            retires.append(chemin)
    return "".join(gardees), retires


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


def fichiers_du_diff(raw: str) -> int:
    """Le nombre de fichiers d'un lot, compté UNE fois pour tout le dépôt.

    Sur les DÉBUTS de ligne `diff --git `, jamais sur les occurrences dans le
    contenu : `qa.py` porte ce littéral, et le compter s'attribuait des
    fichiers fantômes. Sur le diff BRUT : un contenu retiré au modèle reste
    un fichier du lot.

    LA MÊME FONCTION JUGE EN LOCAL, DANS LE JOB `tests` ET ICI.
    `scripts/ci/tranche_brief.py` l'appelle avant tout test long, tout push
    et tout appel modèle : un plafond compté par deux codes finit par être
    deux plafonds, et c'est précisément ce qui a laissé passer treize
    fichiers pour douze jusqu'après une suite complète (#478, 2026-09-15).
    """
    return sum(1 for line in raw.splitlines()
               if line.startswith("diff --git "))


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
    entier = [{"path": None, "part": 1, "of": 1, "first_line": 1,
               "last_line": len(body.splitlines()), "context": "",
               "primary": body}]
    if len(body) <= limit:
        return entier

    morceaux, buf, buf_debut = [], "", None

    def vider():
        nonlocal buf, buf_debut
        if buf:
            morceaux.append({"path": None, "part": 1, "of": 1,
                             "first_line": buf_debut,
                             "last_line": buf_debut
                             + len(buf.splitlines()) - 1,
                             "context": "", "primary": buf})
            buf, buf_debut = "", None

    for first_line, section in _sections(body):
        if len(section) > limit:
            vider()
            morceaux.extend(_split_one_file(first_line, section, limit))
        elif len(buf) + len(section) > limit:
            vider()
            buf, buf_debut = section, first_line
        else:
            if buf_debut is None:
                buf_debut = first_line
            buf += section
    vider()
    return morceaux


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


def _derniere_ligne_verdict(text: str) -> "str | None":
    """La dernière ligne qui se présente comme un verdict, décorations ôtées.

    LA DERNIÈRE : une réponse qui CITE la consigne avant de juger est la
    forme la plus banale. « Se présente comme un verdict » veut dire
    commencer par le mot VERDICT — `VERDICT : PASS` en est une, mal formée.
    """
    for line in reversed((text or "").splitlines()):
        s = line.strip().lstrip("`*_ ").rstrip("`*_ ")
        if re.match(r"VERDICT\b", s.upper()):
            return s
    return None


def classer(reponse) -> str:
    """L'issue d'UN morceau, parmi cinq — et PASS seulement sur un verdict
    EXACT.

    UNE RÉPONSE QU'ON NE COMPREND PAS N'EST PAS UN FEU VERT. UNE LIGNE QUI
    CONTIENT LES DEUX VERDICTS N'EN REND AUCUN : si le modèle CITAIT la
    consigne au lieu de juger, un parseur par `startswith` lisait PASS —
    fail-open exactement sur le cas où le modèle n'a pas jugé (constat [Q5]
    du gate sur sa propre livraison). ET PASS EST UN JETON, PAS UN PRÉFIXE :
    « PASSABLE » ou « PASS SOUS RÉSERVE » ne sont pas des feux verts. On
    tolère une parenthèse (« PASS (aucun constat) ») et rien d'autre.
    """
    if isinstance(reponse, BaseException):
        return PANNE_API
    text = (reponse or "").strip()
    if not text or EMPTY_ANSWER in text:
        return PANNE_API
    ligne = _derniere_ligne_verdict(text)
    if ligne is None:
        return ABSTENTION
    if not ligne.upper().startswith(VERDICT_LINE):
        return MAL_FORME
    tail = ligne.upper().split(VERDICT_LINE, 1)[1]
    jeton = re.sub(r"[^A-Z]", "", re.sub(r"\([^)]*\)", " ", tail))
    return {PASS: PASS_VALIDE, BLOCK: BLOCK_VALIDE}.get(jeton, MAL_FORME)


def verdict_of(text: str) -> str:
    """PASS/BLOCK lu dans la réponse — et BLOCK par défaut.

    UNE SEULE LECTURE, CELLE DE `classer` : PASS si et seulement si la
    réponse est un PASS valide. BLOCK valide, abstention, verdict mal formé
    et panne ne sont jamais un feu vert.
    """
    return PASS if classer(text) == PASS_VALIDE else BLOCK


def appels_paralleles(call, briefs: list, largeur: int = QA_PARALLELE,
                      out=lambda _s: None) -> list:
    """Un appel par brief, `largeur` au plus en vol, RENDUS DANS L'ORDRE.

    L'ordre est la propriété qui compte. Sans buffer ordonné, le journal,
    les constats et le récapitulatif sortiraient dans l'ordre d'ARRIVÉE —
    un ordre que personne ne peut relire et qui change à chaque passage sur
    le même diff.

    Ce qui lève est RENDU, pas propagé : une panne d'appel n'est pas un
    verdict, mais elle ne doit pas non plus emporter les verdicts des
    autres morceaux. Le lecteur en fait un BLOCK, comme avant.

    AUCUN CAP D'ATTENTE ICI, ET C'EST DÉLIBÉRÉ. Une première version en
    posait un sur la lecture du futur — il ne bornait que cette lecture,
    jamais le fil : `shutdown(wait=True)` à la sortie du `with` attend de
    toute façon que tous les fils soumis se terminent, et un fil Python ne
    s'interrompt pas. Le cap annonçait donc une borne qu'il ne tenait pas,
    ce qui est pire que pas de cap : un run bloqué aurait paru borné.
    **Le seul délai réel est celui du client HTTP**, et son expiration
    lève — donc elle emprunte le chemin de l'exception, BLOCK sur ce
    morceau. Au-delà, la borne est le `timeout-minutes` du job, exactement
    comme en séquentiel. Un test relit ce fichier pour s'en assurer, donc
    les deux noms interdits n'y apparaissent pas, pas même ici.

    LA PROGRESSION SE VOIT PENDANT L'ATTENTE. Sans `out`, plus aucune ligne
    ne sortirait tant que le lot entier n'a pas fini : un run bloqué
    deviendrait indiscernable d'un run normal pour qui suit le journal.
    """
    with ThreadPoolExecutor(max_workers=largeur) as pool:
        futurs = [pool.submit(call, QA_PROMPT, brief) for brief in briefs]
        rangs = {futur: i for i, futur in enumerate(futurs, 1)}
        for fini in as_completed(futurs):
            out(f"… réponse reçue pour le morceau {rangs[fini]}"
                f"/{len(futurs)}")
        rendus = []
        for futur in futurs:
            try:
                rendus.append(futur.result())
            except Exception as e:                    # noqa: BLE001
                rendus.append(e)
    return rendus


def _lire_reponse(reponse, out) -> str:
    """L'issue d'UN morceau, lue sur ce que l'appel a rendu — et DITE.

    LA DISTINCTION QUI MANQUAIT. Le premier passage sur le diff corrigé
    a rendu `BLOCK` alors qu'aucun modèle n'avait rien dit : le
    raisonnement avait mangé tout le budget de sortie. Un opérateur
    lisant ce BLOCK aurait « corrigé » du code que personne n'a jugé.
    Depuis le 2026-09-13, la distinction va jusqu'au code de sortie : une
    panne, une abstention ou une ligne illisible ne sont pas vertes, et ne
    sont pas un BLOCK sur le code.
    """
    classe = classer(reponse)
    if isinstance(reponse, BaseException):
        out(f"!! GATE INDISPONIBLE ({type(reponse).__name__}: {reponse}) — "
            "ce n'est PAS un verdict sur le code.")
        return classe
    text = (reponse or "").strip()
    if classe == PANNE_API:
        out("!! GATE INDISPONIBLE : réponse VIDE de tous les modèles — ce "
            "n'est PAS un verdict sur le code. Le raisonnement a consommé "
            "tout le budget de sortie ; réduire MAX_DIFF_CHARS ou "
            "augmenter QA_MAX_TOKENS.")
        return classe
    out(text)
    # QUEL MODÈLE A RÉPONDU. `_anthropic_call` bascule en silence, et ce
    # projet a déjà payé un mois de Fable facturé au tarif Opus par un
    # repli muet. Vincent a tranché « Sonnet, pas Fable » : un repli doit
    # se voir, sinon la décision de coût est annulée par une exception
    # que personne ne lit.
    first = text.splitlines()[0].strip()
    if first.startswith("[") and "sonnet" not in first.lower():
        out(f"\n!! REPLI MODÈLE : {first} a répondu, pas Sonnet. "
            "Coût 3-5x, et la décision « Sonnet, pas Fable » est contournée.")
    if classe == ABSTENTION:
        out(f"!! ABSTENTION : aucune ligne `{VERDICT_LINE}` — le relecteur "
            "n'a pas jugé ce morceau. Ce n'est PAS un verdict sur le code.")
    elif classe == MAL_FORME:
        out(f"!! VERDICT MAL FORMÉ : « {_derniere_ligne_verdict(text)} » — "
            f"ni `{VERDICT_LINE} {PASS}` ni `{VERDICT_LINE} {BLOCK}`. Ce "
            "n'est PAS un verdict sur le code.")
    return classe


#: Ce qui, dans le texte d'un morceau non jugé, dit POURQUOI.
_PREUVES_INCOMPLETES = ("!! ABSTENTION", "!! VERDICT MAL FORMÉ",
                        "!! GATE INDISPONIBLE")


def _conclure(classes: list, texts: list, out, appels: int) -> int:
    """Les récapitulatifs, la ligne `QA:` et la sortie.

    UN BLOCK ET UN JUGEMENT INCOMPLET SE RAPPORTENT TOUS LES DEUX : le
    premier demande de corriger du code, le second de rejouer un gate qui
    n'a pas jugé. Taire l'un parce que l'autre suffit à ne pas passer ferait
    perdre une action. La sortie est 1 dès qu'un BLOCK valide existe.
    """
    n = len(classes)
    blocks = [i for i, c in enumerate(classes, 1) if c == BLOCK_VALIDE]
    incomplets = [i for i, c in enumerate(classes, 1) if c in INCOMPLETS]
    # LE RÉCAPITULATIF, À LA FIN, PARCE QUE C'EST LÀ QU'ON LIT.
    # Deux passages de suite ont rendu BLOCK avec le morceau fautif
    # enterré au milieu de milliers de lignes : j'ai corrigé ce que je
    # voyais et relancé sans savoir ce qui bloquait. Un verdict dont la
    # raison n'est pas lisible depuis la fin du log est un verdict que
    # personne n'applique — la classe « qui lit la sortie », question 3
    # de sa propre grille, retournée contre le gate.
    if blocks:
        out("\n=== POURQUOI ÇA BLOQUE ===")
        for i in blocks:
            out(f"\n--- morceau {i}/{n} ---")
            # LE CONSTAT ENTIER, pas ses premières lignes : un constat qui
            # court sur deux phrases était COUPÉ EN PLEIN MILIEU.
            keep, seen_finding = [], False
            for line in texts[i - 1].splitlines():
                s = line.strip()
                if s.startswith("[Q") or s.startswith("!!"):
                    seen_finding = True
                if seen_finding:
                    keep.append(line.rstrip())
            for line in keep or texts[i - 1].splitlines():
                out(line.rstrip())
    if incomplets or not classes:
        out("\n=== POURQUOI LE JUGEMENT EST INCOMPLET ===")
        if not classes:
            out("aucun morceau n'a été soumis au relecteur : rien n'est jugé.")
        for i in incomplets:
            out(f"- morceau {i}/{n} : {classes[i - 1]}")
            for line in texts[i - 1].splitlines():
                if line.strip().startswith(_PREUVES_INCOMPLETES):
                    out(f"  {line.strip()}")
    detail = [f"{classes.count(PASS_VALIDE)}/{n} morceaux PASS"]
    for classe, nom in ((BLOCK_VALIDE, BLOCK), (ABSTENTION, ABSTENTION),
                        (MAL_FORME, MAL_FORME), (PANNE_API, PANNE_API)):
        if classes.count(classe):
            detail.append(f"{classes.count(classe)} {nom}")
    if not classes:
        detail.append("aucun morceau soumis")
    if blocks:
        etat = f"{BLOCK} + INCOMPLET" if incomplets else BLOCK
        sortie = SORTIE_BLOCK
    elif incomplets or not classes:
        etat, sortie = "INCOMPLET", SORTIE_INCOMPLET
    else:
        etat, sortie = PASS, SORTIE_PASS
    out("\n---")
    _terminer(out, appels, f"{etat}  ({' · '.join(detail)})")
    return sortie


def _terminer(out, appels: int, verdict: str) -> None:
    """LA SEULE ÉMISSION TERMINALE. Les appels réels au modèle, redemandes
    comprises, puis la ligne `QA:` — adjacents, une fois par passage : la
    clôture lit ce compteur, et il fait foi sur le nombre de morceaux."""
    out(f"QA-APPELS: {appels}")
    out(f"QA: {verdict}")


def run_qa(base: str = "origin/main", env: "dict | None" = None,
           call=None, out=print, diff: "str | None" = None,
           head: str = "HEAD", compteur: "list | None" = None) -> int:
    """0 quand chaque morceau a rendu un PASS valide, 1 quand un BLOCK
    valide existe (ou que le gate refuse la forme du lot), 2 quand le
    jugement est incomplet."""
    def fin(verdict):                  # aucun appel n'a encore eu lieu
        _terminer(out, 0, verdict)
    try:
        # `diff` (les tests, un diff déjà en main) est du diff BRUT : il
        # n'a pas d'intro à retrouver.
        intro, raw = ("", diff) if diff is not None \
            else diff_of(base, head=head)
    except GitFailed as e:
        # Fail CLOSED, comme pour l'API : un outillage qui ne répond pas
        # ne peut pas autoriser un merge. Et ce n'est pas un BLOCK sur le
        # code : rien n'a été jugé.
        fin(f"INCOMPLET — git n'a pas pu produire le diff ({e}) ; rien "
            "n'est jugé, et rien ne passe.")
        return SORTIE_INCOMPLET
    # LE VIDE SE LIT SUR LA SORTIE BRUTE DE `git diff`, jamais sur la
    # prose assemblée : c'est le seul endroit qu'un message de commit ne
    # peut pas contrefaire.
    if not raw.strip():
        fin("diff vide — rien à juger.")
        return 0
    if call is None:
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
    # CHAQUE APPEL RÉEL SE COMPTE, même celui qui lève.
    compteur = [0] if compteur is None else compteur
    modele = call
    def call(prompt, brief):
        compteur[0] += 1
        return modele(prompt, brief)
    out(f"# QA — gate de livraison (base {base})\n")

    # UNE LIGNE QU'AUCUN DÉCOUPAGE NE FAIT TENIR EST UN REFUS, ET IL TOMBE
    # AVANT LE MOINDRE APPEL MODÈLE. On ne tronque pas : une ligne de diff
    # coupée en son milieu ne dit plus si elle ajoute ou retire, et le
    # relecteur n'a aucun moyen de savoir qu'elle a été coupée.
    soumis, retires = sans_contenus_retires(raw)
    for chemin in retires:
        # LE RETRAIT EST DIT AU RELECTEUR : sans cette phrase, il verrait
        # dans la forme un fichier annoncé et absent du diff.
        intro += (f"\n\nLe contenu de `{chemin}` est retiré de ce diff : "
                  f"{RAISONS_DU_RETRAIT[chemin]}. Son chemin reste dans la "
                  "forme ci-dessus.")
    try:
        chunks = split_diff(soumis)
    except DiffTooDense as dense:
        fin(f"une ligne seule dépasse ce qu'un morceau peut porter — "
            f"{dense.path}, ligne {dense.line_no} : {dense.length} "
            f"caractères pour un budget de {dense.budget}.")
        out("Aucun découpage ne la fait tenir, et la tronquer ferait juger "
            "une ligne que personne ne peut relire. Le remède est dans le "
            "fichier : couper cette ligne.")
        out(f"{VERDICT_LINE} {BLOCK}")
        return 1
    # AUCUN PLAFOND DE FICHIERS (réforme du 2026-09-21) : le gate relit ce
    # qu'on lui nomme ; seul le plafond de MORCEAU ci-dessous borne la
    # lecture, parce qu'un morceau illisible rend une panne, pas un verdict.
    # LE GARDE DE TAILLE RESTE, ET IL EST DÉSORMAIS UN INVARIANT.
    #
    # `split_diff` garantit qu'aucun morceau ne dépasse le plafond ; si
    # l'un le dépasse quand même, c'est un défaut du découpeur et non une
    # livraison trop grosse. On bloque alors sans appeler : un gate qui
    # envoie ce qu'il sait illisible rend un verdict décoratif. Ce garde
    # n'a plus de raison de tomber — c'est exactement pour ça qu'il reste.
    trop_gros = [m for m in chunks if len(morceau_text(m)) > MAX_DIFF_CHARS]
    if trop_gros:
        out(f"!! le découpeur a rendu un morceau au-dessus de "
            f"{MAX_DIFF_CHARS} caractères — c'est un défaut du gate, pas "
            "de la livraison.")
        for m in trop_gros:
            out(f"  {m['path'] or '(plusieurs fichiers)'} morceau "
                f"{m['part']}/{m['of']} : {len(morceau_text(m))} caractères")
        fin(f"INCOMPLET  (0/{len(chunks)} morceaux PASS · défaut du "
            "découpeur)")
        return SORTIE_INCOMPLET
    # LES EN-TÊTES D'ABORD, LES APPELS ENSUITE, LA LECTURE EN DERNIER.
    # Composer les briefs avant de partir garantit que le parallélisme ne
    # change RIEN à ce qui est envoyé : mêmes morceaux, même prompt, même
    # budget, même rang affiché.
    tags, briefs = [], []
    for i, chunk in enumerate(chunks, 1):
        # LE RANG DIT AUSSI DE QUOI IL EST LE RANG. « Morceau 3/8 » sur un
        # fichier découpé laisse croire à huit fichiers ; le chemin et la
        # partie i/n du FICHIER sont ce qui permet de lire le constat.
        situe = (f" — `{chunk['path']}`, partie {chunk['part']}/{chunk['of']}"
                 f" du fichier, lignes {chunk['first_line']}"
                 f"–{chunk['last_line']} du diff"
                 if chunk["path"] else "")
        tag = f"\n## Morceau {i}/{len(chunks)}{situe}\n"
        tags.append(tag)
        briefs.append(f"{intro}\n{tag}\n## Diff (ce morceau)\n\n"
                      + morceau_text(chunk))

    reponses = appels_paralleles(call, briefs, out=out)
    # UNE ABSTENTION SE REDEMANDE UNE FOIS, ET ELLE SEULE (mandat Vincent
    # 2026-09-17). Un morceau sans ligne de verdict faisait rejouer le gate
    # entier (#504). Il repart avec LE MÊME brief et LE MÊME prompt ; un
    # verdict écrit — BLOCK ou mal formé — et une panne ne se redemandent
    # jamais, et une seconde abstention reste un jugement incomplet.
    for i, reponse in enumerate(reponses):
        if classer(reponse) != ABSTENTION:
            continue
        out(f"… morceau {i + 1}/{len(chunks)} sans ligne de verdict : "
            "redemandé une fois, mêmes octets, même prompt")
        try:
            reponses[i] = call(QA_PROMPT, briefs[i])
        except Exception as e:                        # noqa: BLE001
            reponses[i] = e
    classes, texts = [], []
    for i, (tag, reponse) in enumerate(zip(tags, reponses), 1):
        out(tag)
        said = []

        def tee(s, _said=said):
            _said.append(str(s))
            out(s)

        classe = _lire_reponse(reponse, tee)
        # LA CLASSE DE CHAQUE MORCEAU, AU JOURNAL : un BLOCK sur le code et
        # un morceau que personne n'a jugé ne se lisent plus pareil.
        tee(f"→ morceau {i}/{len(chunks)} : {classe}")
        classes.append(classe)
        texts.append("\n".join(said))
    return _conclure(classes, texts, out, compteur[0])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="origin/main",
                    help="ref to diff against (default origin/main)")
    ap.add_argument("--head", default="HEAD",
                    help="ref under review (default HEAD; the VPS runs "
                         "the gate on FETCH_HEAD because the API key "
                         "lives only there)")
    args = ap.parse_args(argv)
    # UNE TRACE PYTHON SORT 1, et 1 veut dire « un BLOCK sur le code ». Un
    # gate qui plante n'a rien jugé : 2, et la cause est dite.
    compteur = [0]
    try:
        return run_qa(args.base, dict(os.environ), head=args.head,
                      compteur=compteur)
    except Exception as e:                                # noqa: BLE001
        _terminer(print, compteur[0], f"INCOMPLET — le gate a levé "
                  f"{type(e).__name__}: {e} ; rien n'est jugé, et rien ne "
                  "passe.")
        return SORTIE_INCOMPLET


if __name__ == "__main__":
    raise SystemExit(main())
