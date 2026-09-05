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


def split_diff(body: str, limit: int = MAX_DIFF_CHARS) -> list:
    """Découpe le diff en morceaux RELUS, jamais tronqués en silence.

    TRONQUER, C'EST LA QUESTION 5 DE LA GRILLE APPLIQUÉE AU GATE
    LUI-MÊME : une revue amputée rend un verdict sur un artefact partiel
    en ayant l'air d'avoir tout lu — vert par absence. On coupe donc sur
    les frontières de FICHIER (`diff --git`) et on relit chaque morceau.
    """
    if len(body) <= limit:
        return [body] if body.strip() else []
    files, cur = [], []
    for line in body.splitlines(keepends=True):
        if line.startswith("diff --git ") and cur:
            files.append("".join(cur))
            cur = []
        cur.append(line)
    if cur:
        files.append("".join(cur))
    chunks, buf = [], ""
    for f in files:
        # Un seul fichier plus gros que la limite part seul : le couper
        # en deux au milieu d'un hunk produirait un contexte illisible.
        if len(f) > limit:
            if buf:
                chunks.append(buf)
                buf = ""
            chunks.append(f)
        elif len(buf) + len(f) > limit:
            chunks.append(buf)
            buf = f
        else:
            buf += f
    if buf:
        chunks.append(buf)
    return chunks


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
           head: str = "HEAD") -> int:
    """0 quand le diff passe le gate, 1 quand il est bloqué."""
    try:
        # `diff` (les tests, un diff déjà en main) est du diff BRUT : il
        # n'a pas d'intro à retrouver.
        intro, raw = ("", diff) if diff is not None \
            else diff_of(base, head=head)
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

    chunks = split_diff(raw)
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
    # UN MORCEAU QU'ON NE PEUT PAS LIRE NE SE JUGE PAS — ET ON LE DIT
    # AVANT D'APPELER.
    #
    # `split_diff` laisse partir SEUL un fichier plus gros que la limite :
    # le couper au milieu d'un hunk produirait un contexte illisible. Mais
    # le laisser partir entier reproduit exactement la panne qu'on vient
    # de payer — le modèle épuise son budget et rend vide. Le gate bloque
    # donc ici, en NOMMANT le fichier et sa taille : sans ce nom, on
    # relance en aveugle sur un diff dont on ne sait pas ce qui coince.
    #
    # Le remède n'est pas dans ce fichier : c'est de découper la
    # livraison. Le dire est le seul service que le gate peut rendre.
    trop_gros = [c for c in chunks if len(c) > MAX_DIFF_CHARS]
    if trop_gros:
        out(f"QA: un fichier dépasse à lui seul {MAX_DIFF_CHARS} "
            "caractères de diff — il ne peut pas être relu d'un bloc, et "
            "le modèle rendrait vide avant d'écrire un mot.")
        for chunk in trop_gros:
            noms = [ln.split(" b/")[-1].strip() for ln in chunk.splitlines()
                    if ln.startswith("diff --git ")]
            out(f"  {', '.join(noms) or '(fichier sans en-tête)'} : "
                f"{len(chunk)} caractères")
        out("Découper la livraison est PLUS RAPIDE que de relancer une "
            "revue qui ne peut pas aboutir.")
        out(f"QA: {BLOCK}  (0/{len(chunks)} morceaux PASS)")
        return 1
    verdicts, texts = [], []
    for i, chunk in enumerate(chunks, 1):
        tag = f"\n## Morceau {i}/{len(chunks)}\n"
        out(tag)
        said = []

        def tee(s, _said=said):
            _said.append(str(s))
            out(s)

        verdicts.append(_review_one(
            call, f"{intro}\n{tag}\n## Diff (ce morceau)\n\n", chunk, tee))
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
