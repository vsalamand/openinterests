#!/usr/bin/env python3
"""Automated review panel (2026-08-01, reader workflow made repeatable).

The reader's highest-yield iteration loop was manual: paste the day's brief
into Claude, Grok and ChatGPT and collect three independent critiques — it
caught the CVD-units bug, the collapsed value area, the missed expiry.
This automates the paste.

Vendors come from the keys present in the environment:
  ANTHROPIC_API_KEY  (always there on the VPS)
  OPENAI_API_KEY     (optional — adds a ChatGPT reviewer)
  XAI_API_KEY        (optional — adds a Grok reviewer)
With several vendors, each gets the SAME hybrid reviewer prompt (that is
the reader's manual protocol: identical ask, model diversity does the
work). With Anthropic alone, three distinct personas replace the vendor
diversity: data-integrity auditor, paying swing trader, product editor.

Output is markdown on stdout — the panel workflow dumps it into the job
logs, where the reader and the dev session both read it. The panel NEVER
modifies anything: it produces input for the next iteration, not actions.

Usage (VPS): PYTHONPATH=src python analysis/panel.py [--assets BTC,ETH]
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests import shadow
from openinterests.data.http import HttpError, post_json

REPO = Path(__file__).resolve().parent.parent
BRIEFS = REPO / "briefs"
METRICS = REPO / "data" / "metrics.jsonl"

#: Token usage of THIS process, appended by every vendor call — text and
#: vision alike. The budget line said "hors panels (non instrumentés)" for
#: a week and the reviewers filed it every round: the panels are the one
#: unmeasured half of a 50$/month cap.
#:
#: A module-level accumulator rather than a threaded parameter because the
#: reviewers are closures handed to `run_panel`, and one process is exactly
#: one panel round — there is nothing to keep separate.
#:
#: TOKENS, NOT DOLLARS. This repo has a rate card for the two Claude models
#: the pipeline generates with, and none for Fable, Grok or Gemini. A
#: dollar figure would be a number I made up, on the one line whose whole
#: job is to say whether we are under the cap.
USAGE: list = []


def _meter(vendor: str, model: str, tin, tout,
           cache_read=0, cache_write=0) -> None:
    try:
        row = {"vendor": vendor, "model": model,
               "in": int(tin or 0), "out": int(tout or 0)}
        # Cache traffic (2026-08-10): reads bill ~0.1x, writes ~1.25x — the
        # COÛTS line can now say whether the caching actually lands.
        if cache_read or cache_write:
            row["cache_read"] = int(cache_read or 0)
            row["cache_write"] = int(cache_write or 0)
        USAGE.append(row)
    except (TypeError, ValueError):     # a fake response, a vendor quirk
        pass

#: Cost arbitration (2026-08-10, Vincent, mirroring the chart-vision call
#: of 2026-08-08 — "juger des pixels contre un standard n'a pas besoin du
#: modèle profond"): the daily panel judges TEXT against written lenses
#: (REGISTRE, product rubrics) with four vendors cross-checking each
#: other — that is volume work, Sonnet's grid slot. Frontier work (comex
#: rounds scoring product plans/protocol design, the weekly 10x ideas
#: pass) keeps Fable first: FRONTIER_ANTHROPIC_MODELS below.
ANTHROPIC_MODELS = ("claude-sonnet-5", "claude-fable-5")
#: Comex/research consult rounds and the 10x pass: maximum intelligence
#: on judgment/ideation, Sonnet as fallback when the key lacks Fable
#: access.
FRONTIER_ANTHROPIC_MODELS = ("claude-fable-5", "claude-sonnet-5")
OPENAI_MODEL = "gpt-5.2"
XAI_MODEL = "grok-4"
GEMINI_MODEL = "gemini-3.6-flash"  # probed 2026-08-03: the free tier closed the 2.5 family to new
# accounts (2.5-pro 429 quota-zero, 2.5-flash 404 "no longer available to new
# users"); the key serves the Gemini 3.x family. OI_GEMINI_MODEL overrides.

#: Mandatory output format, shared by every product context.
_FORMAT = (
    "FORMAT DE SORTIE OBLIGATOIRE : "
    "1) BUGS DONNÉES (cite la ligne exacte + le fix ; si aucun, dis-le en une "
    "ligne) ; 2) AMÉLIORATIONS (chacune : citation, problème, fix concret) ; "
    "3) DONNÉES MANQUANTES : quelles infos/timeframes/indicateurs manquent "
    "pour améliorer LA PERFORMANCE DE TRADING du lecteur — pour chaque ajout, "
    "précise la décision qu'il changerait (un ajout qui ne change aucune "
    "décision ne vaut rien) ; 4) LE LEVIER N°1 : l'unique changement au plus "
    "fort impact. Pas de flatterie, pas de remplissage.\n\n"
)

#: Product constraints prepended to every reviewer prompt: without them the
#: panels re-litigate settled decisions (probabilities, sizing, timeframe
#: choices) instead of finding new problems. One context per product — a
#: tactical brief judged against swing constraints produces noise.
CONTEXT = (
    "CONTEXTE PRODUIT (contraintes actées, ne les remets pas en cause) : brief "
    "SWING (horizon 2-5 sessions), triggers évalués sur la clôture daily 00:00 "
    "UTC (une mèche ne compte pas), R:R minimum 2:1 sinon 'observation only', "
    "plans conditionnels uniquement (jamais de prédiction ni de sizing), pas "
    "de probabilités subjectives (grades A/B/C), chaque chiffre doit exister "
    "dans les données sources. " + _FORMAT
)

CONTEXT_TACTICAL = (
    "CONTEXTE PRODUIT (contraintes actées, ne les remets pas en cause) : brief "
    "DAY TRADE (intraday, horizon ~12h, publié 13:00 UTC avant l'ouverture de "
    "New York, jours de semaine), triggers évalués sur la clôture de bougie 4h (une mèche ne "
    "compte pas), structure de session légitime comme niveau de plan (plus "
    "haut/bas de la veille, murs d'ordres, value area de session), friction "
    "~0.2R par trade intraday assumée dans le texte, R:R minimum 2:1 sinon "
    "'observation only', plans conditionnels uniquement (jamais de sizing), "
    "pas de probabilités subjectives (grades A/B/C), chaque chiffre doit "
    "exister dans les données sources. " + _FORMAT
)

#: The reader's own manual protocol, verbatim spirit (2026-08-01): "place
#: yourself as a crypto trader, evaluate the analysis AND the copywriting,
#: and say what would make it 10x better and more engaging".
HYBRID = (
    "Place-toi comme un trader crypto expérimenté qui reçoit ce brief chaque "
    "matin. Évalue deux choses : (1) L'ANALYSE — note /5 : intégrité des "
    "données (unités cohérentes avec l'actif, géométrie des triggers, R:R, "
    "niveaux du plan présents dans la table), qualité de lecture du marché, "
    "utilité de décision (event risk, zone d'attente, invalidations). "
    "(2) LE COPYWRITING — note /5 : le test premier est la LISIBILITÉ pour "
    "un lecteur intelligent non professionnel — un ami malin qui ne trade "
    "pas doit comprendre chaque phrase en une seule lecture (2026-08-06 : "
    "« le brief doit être facile à lire au quotidien ; s'il se travaille, "
    "on fait fausse route »). Ensuite : clarté, rythme, engagement, ce qui "
    "donne envie de le lire chaque jour vs ce qui ennuie. Toute phrase qui "
    "exige un dictionnaire de trading coûte des points, SAUF le vocabulaire "
    "porteur du plan (trigger, invalidation, R:R, candle close, value area, "
    "wall). Puis la partie la plus "
    "importante : QUE FAUDRAIT-IL POUR LE RENDRE 10x MEILLEUR ET PLUS "
    "ENGAGEANT ? Sois ambitieux et concret — format, contenu, angle, ce que "
    "les meilleures newsletters de trading font et que celle-ci ne fait pas. "
    "Direct, pas de flatterie. 450 mots maximum, en français."
)
PERSONAS = [
    ("auditeur data", (
        "Tu es un auditeur d'intégrité de données impitoyable. Ce brief crypto "
        "est généré automatiquement : cherche les bugs de données — unités "
        "incohérentes avec l'actif, value area de largeur nulle, trigger déjà "
        "rempli par les clôtures récentes, R:R mal calculé, niveau utilisé "
        "dans le plan mais absent de la table, chiffre incohérent entre "
        "sections. Liste UNIQUEMENT les problèmes trouvés avec leur sévérité, "
        "ou dis explicitement qu'il n'y en a pas. 250 mots max, en français.")),
    ("trader payant", HYBRID),
    ("éditeur produit", (
        "Tu es un copywriter de newsletters financières à succès. Ce brief "
        "est lu sur mobile en moins de 2 minutes, chaque jour — le test : "
        "un lecteur intelligent qui ne trade pas professionnellement doit "
        "comprendre chaque phrase en une lecture, sans dictionnaire. Juge "
        "le copywriting : lisibilité d'abord, puis clarté, rythme, "
        "hiérarchie, engagement — qu'est-ce qui donnerait envie de le lire "
        "chaque matin et de le recommander ? "
        "Note /5 + ce qu'il faudrait pour le rendre 10x plus engageant. "
        "300 mots max, en français.")),
]


#: The TRADING-AGENT product's review lens (reader ask 2026-08-06: "as-tu
#: les feedbacks des panels ia ?" — it had none). REALIGNED 2026-08-10:
#: the lens still described the pre-split merged product ("un LIVRE DE
#: POSITIONS… le bloc TODAY et le record cumulé") after the events/state
#: split (Vincent 2026-08-07) moved the whole state half to the dashboard
#: — so four voices unanimously scored a correct event notification 1/5
#: for not being the book it is forbidden to be. The exact category error
#: the split's own diagnosis named, one level up.
AGENT_PROMPT = (
    "Tu reçois ce message de ton agent de trade sur Telegram, sur mobile. "
    "Ce n'est PAS une analyse de marché, et ce n'est PLUS un livre de "
    "positions : depuis la séparation événements/état (décision produit "
    "2026-08-07), l'ÉTAT — livre complet, exposition en R, track record, "
    "chart du livre — vit sur le DASHBOARD, pas ici. Ce message est une "
    "NOTIFICATION D'ÉVÉNEMENT, envoyée seulement quand quelque chose "
    "S'EST PASSÉ : une carte résolue (post-mortem de 3 lignes) ou une "
    "carte émise aujourd'hui en relation avec une carte portée (⚠ "
    "conflit, ↳ add-on). Un jour calme n'envoie rien ; les fills sont "
    "silencieux par décision (seul le résultat enseigne). Ne réclame "
    "donc PAS le livre complet, un bloc TODAY, le record cumulé ni les "
    "distances des autres positions : ils sont sur le dashboard PAR "
    "DÉCISION, pas oubliés ici. Test principal : l'événement se "
    "comprend-il SEUL en 5 secondes — quelle carte, quel fait nouveau, "
    "quelle relation au portefeuille ? Juge : clarté de l'événement, "
    "lisibilité mobile, information manquante POUR COMPRENDRE CET "
    "ÉVÉNEMENT, information en trop. NE demande PAS de taille de "
    "position ni de montant en euros : aucun capital n'est engagé "
    "pendant la calibration — une carte = 1R de risque, défini par son "
    "stop. Ne demande PAS non plus de règle de résolution pour le "
    "marqueur ⚠ (« hedge ou fermeture ? ») : RIEN n'est exécuté, deux "
    "cartes opposées se résolvent indépendamment. Problèmes concrets "
    "avec leur fix, du plus grave au plus mineur, puis note /5. "
    "200 mots max, en français."
)

#: The CHECK-IN's own lens (Vincent 2026-08-07: "le check-in aussi doit
#: être évalué par le panel"). It is the artefact the reader receives FIVE
#: days a week — more often than the full brief — and it had no instrument
#: at all, because "no panel on check-in days" was a COST decision that
#: got repeated as if it were a quality one.
CHECKIN_PROMPT = (
    "Tu reçois ce check-in quotidien de 06:30 UTC sur mobile. Ce n'est PAS "
    "un brief complet : c'est une ALERTE de continuité, à coût zéro, dont "
    "la forme est ARBITRÉE et volontairement minimale (décision produit "
    "2026-08-07) — la posture du jour, la distance au déclencheur le plus "
    "PROCHE, et le brief de référence. Ne demande donc pas le second "
    "déclencheur, le spot, un bloc statut ni le "
    "biais : ils ont été retirés exprès, ce que fait chaque côté du range "
    "est le travail du BRIEF. L'ÉVÉNEMENT du jour est de retour par "
    "décision de Vincent (2026-08-08, renversant K-10) : UNE mention, "
    "seulement quand il tombe avant la clôture de ce soir — c'est sa "
    "conséquence. Ne réclame ni scénario ni consensus autour. "
    # Vincent, 2026-08-08, arbitrant deux voix qui se contredisaient sur
    # la même phrase : nommer ce qu'une clôture DÉCLENCHE est mécanique
    # (ça se lit sur le plan en cours), là où C-07 interdit une LECTURE
    # de marché. Sans cette ligne, une voix file K-25 quand la
    # conséquence manque et l'autre file C-07 quand elle est là.
    "En revanche, dire ce qu'une CLÔTURE DÉCLENCHE — « une clôture sous "
    "63,700 déclenche le short » — est AUTORISÉ et voulu "
    "(arbitrage Vincent 2026-08-08) : c'est mécanique, ça se lit sur le "
    "plan en cours, ce n'est pas une lecture de marché. Ne le file pas "
    "comme une clause de biais. Le niveau le plus proche peut donc "
    "apparaître DEUX fois — dans le range puis dans cette phrase — parce "
    "que la seconde porte ce que le range ne porte pas : lequel est le "
    "plus proche, à quelle distance, et ce qu'une clôture au travers "
    "fait. Ce n'est pas une répétition. "
    # K-24 est fermée : dater la clôture EN PLUS de « tonight's » était la
    # double datation retirée au round 12. Et « Watch » est une posture,
    # pas un verbe d'exécution — le lecteur n'exécute pas.
    "« tonight's 00:00 UTC close » se lit tel quel : c'est ainsi qu'un "
    "trader nomme la clôture quotidienne, et y ajouter la date (« le 09 ») "
    "est la DOUBLE DATATION retirée au round 12 (K-24). De même « Watch » "
    "est une posture, pas une consigne d'exécution. Ne file ni l'une ni "
    "l'autre. "
    "Il est envoyé les jours SANS nouveau brief. "
    "Test principal : en 5 secondes, sais-tu s'il faut faire quelque "
    "chose aujourd'hui ? Juge : la hiérarchie (l'essentiel d'abord), ce "
    "qui manque VRAIMENT pour décider aujourd'hui, ce qui est en trop, et "
    "si un lecteur pourrait le confondre avec un brief complet. Ne demande "
    "PAS d'analyse supplémentaire : sa "
    "valeur est de coûter zéro et de se lire en un instant. Ne demande "
    "pas non plus une ligne de posture en tête (« Posture : flat ») : le "
    "lecteur ne porte rien pendant la calibration, ce serait répéter une "
    "constante ; ni un verbe d'exécution au déclenchement : il n'exécute "
    "pas, le check-in RENVOIE au brief de référence et c'est tout ce "
    "qu'il doit faire. Problèmes "
    "concrets avec leur fix, du plus grave au plus mineur, puis note /5. "
    "200 mots max, en français."
)

#: The DASHBOARD's own lens (Vincent, 2026-08-07). The state half of the
#: trading agent moved here when the daily message was split into events and
#: state, so a reader-facing surface arrived with no instrument — exactly the
#: gap the guardrails forbid.
DASHBOARD_PROMPT = (
    "Tu reçois ce tableau de bord système, une fois par semaine, le "
    "vendredi. Ce n'est PAS une alerte et PAS une analyse de marché : "
    "c'est l'état du système et du portefeuille au repos, consulté sans "
    "urgence — aucun capital n'est engagé pendant la calibration. Il "
    "répond à : les produits sont-ils bons, l'agent progresse-t-il vers "
    "son verdict, l'ops tient-il, combien ça coûte, et qu'est-ce qui est "
    "porté en ce moment. Test principal : en 30 secondes, sais-tu si la "
    "semaine s'est bien passée et ce qui demande une décision ? Juge : "
    "hiérarchie, chiffres manquants pour décider, chiffres en trop, et "
    "toute incohérence entre deux lignes. L'exposition est en R et jamais "
    "en euros : une carte = 1R de risque, défini par son stop ; ne demande "
    "pas de montants. Problèmes concrets avec leur fix, du plus grave au "
    "plus mineur, puis note /5. 200 mots max, en français."
)


#: Chart legibility review (reader ask 2026-08-05: "les charts ne sont pas
#: assez lisibles" — the text panels never SAW the PNG). One vision call per
#: product panel, on the day's plan-chart image.
CHART_PROMPT = (
    "Tu es un trader qui reçoit ce chart sur MOBILE via Telegram, en thème "
    "sombre. Le chart suit délibérément les STANDARDS D'AFFICHAGE "
    "TradingView (décision produit 2026-08-07) : un trade est dessiné avec "
    "l'outil long/short — une ligne d'entrée, une BOÎTE VERTE jusqu'à la "
    "cible, une BOÎTE ROUGE jusqu'au stop, et le ratio net ; le volume "
    "profile est affiché en POC + VAH + VAL dans une seule couleur ; le "
    "prix courant est le marqueur natif de la librairie sur l'axe. Le plan "
    "occupe l'espace à DROITE des bougies (le futur), le contexte marché "
    "est étiqueté à gauche. Ne propose pas de revenir à des lignes "
    "séparées avec étiquettes TP/SL : c'est ce que le standard remplace. "
    "Les charts n'ont pas le même objectif selon le produit : le chart de "
    "BRIEF répond à « où en est-on et qu'est-ce qui me ferait agir » "
    "(structure marché + les deux branches conditionnelles) ; le chart "
    "d'AGENT répond à « qu'est-ce que je porte » — le livre seul. "
    "L'ABSENCE de volume profile sur le chart d'agent est VOULUE : la "
    "structure marché est le mobilier du lecteur, pas celui du "
    "portefeuille ; ne la réclame pas comme un écart au standard. "
    "La ZONE DE NON-TRADE n'est PAS dessinée, par décision de Vincent "
    "(2026-08-07) : ses bords SONT les deux lignes d'entrée déjà sur "
    "l'image et le header en donne les bornes ; trois rendus ont été "
    "essayés et chacun est entré en collision avec le volume profile "
    "ou la boîte de risque. Ne réclame ni bandeau ni hachurage. "
    "Sur le chart d'AGENT, la pastille porte l'ÉTAT ET LE CÔTÉ "
    "(« WAITING SHORT 63,300 ») — décision Vincent 2026-08-08 : depuis un "
    "chart par carte la place existe, et le mot confirme ce que la "
    "couleur ne fait que suggérer sur mobile. Le chart d'agent n'affiche PAS de zone de "
    "non-trade : c'est un LIVRE, pas un plan. "
    "Le POINTILLÉ du prix courant est le marqueur natif de la "
    "librairie, c'est-à-dire le standard lui-même : qu'il traverse "
    "une boîte est normal, ce n'est pas un niveau du plan. "
    # V-84 REFUSÉ, et filé à chaque round depuis le 08-05 : le badge de
    # prix natif couvre la graduation qu'il chevauche sur TradingView
    # aussi. Le dire ici est ce qui a déjà libéré les créneaux gaspillés
    # par « ⚠ sans règle de résolution » (A-21).
    "Que le BADGE de prix natif masque la graduation de l'axe qu'il "
    "chevauche est le comportement de la librairie, identique sur "
    "TradingView : constat REFUSÉ (V-84), ne le refile pas. "
    # La pastille EST posée sur son niveau, qui est l'arête partagée des
    # deux boîtes — la faire flotter, c'est la détacher de ce qu'elle
    # nomme, défaut que cinq rounds ont mis à fermer.
    "Sur le chart d'AGENT, la pastille est posée SUR son niveau — "
    "l'arête que les deux boîtes partagent — et non flottante à côté : "
    "une étiquette détachée de ce qu'elle nomme est le défaut que ce "
    "rendu a mis cinq rounds à fermer. Ne réclame pas qu'elle flotte. "
    # Une carte en attente a un chemin vers son stop comme une carte
    # portée : la boîte rouge ne contredit pas la légende.
    "Une carte EN ATTENTE a elle aussi un chemin vers son stop : sa "
    "boîte rouge ne contredit pas la légende « red = to the stop ». "
    "Juge la LISIBILITÉ et l'UX (pas la qualité du plan) : "
    "hiérarchie visuelle, collisions ou empilements, tailles de texte, "
    "lisibilité des boîtes et de leurs prix, ce qui manque ou ce qui est "
    "en trop pour comprendre en 2 secondes, et tout écart au standard. "
    "Liste les problèmes CONCRETS avec leur fix, du plus grave au plus "
    "mineur, puis note /5. Si c'est bon, dis-le. 200 mots max, en français."
)


#: Every review ends with a machine-readable block so the register updates
#: itself (2026-08-07). Without it the register is a snapshot someone has
#: to remember to write, which is precisely how findings reached their
#: sixth round: precise, free, and never carried to a verdict.
REGISTRE = (
    "\n\nTermine OBLIGATOIREMENT par un bloc, sans autre texte apres lui :\n"
    "REGISTRE:\n"
    "<ID> | persiste|aggrave|partiel|regression|tient | <une ligne>\n"
    "NEW | ouvert | <constat NOUVEAU en une ligne>\n"
    "Une ligne par DEFAUT que tu viens de constater. Reprends l'ID du "
    "registre quand le defaut y figure deja ; n'ecris NEW que pour ce qui "
    "n'y est pas. Aucun ID invente.\n"
    # A reviewer used `persiste` to mean "the FIX persists", i.e. the exact
    # opposite of a defect, and the two rows were journalled as open
    # findings (round 12). The verbs describe the DEFECT, never the fix,
    # and a confirmation has nowhere to go — because it is not a finding.
    "ATTENTION au sens des verbes : ils qualifient le DEFAUT, jamais la "
    "correction. `persiste` = le defaut est TOUJOURS LA. Si au contraire "
    "une correction TIENT, ecris `<ID> | tient | <une ligne>` \u2014 c'est le "
    "seul verbe qui dit que le defaut a disparu, et ces lignes ne "
    "comptent pas comme du travail restant."
)

def _billing_hint(err) -> str:
    """Name the failure class the operator must ACT on: an exhausted
    balance is not a transient, and no retry or model swap fixes it."""
    s = f"{type(err).__name__}: {err}".lower()
    if any(w in s for w in ("credit", "billing", "quota", "insufficient",
                            "payment", "429")):
        return " (looks like exhausted credits/quota — recharge the console)"
    return ""


def _vision_compat_call(png_bytes: bytes, prompt: str, *, url: str, key: str,
                        model: str, poster=post_json) -> str:
    """Vision review through an OpenAI-compatible endpoint (Gemini, xAI).

    The chart review used to be Anthropic-only: an exhausted Anthropic
    balance took the visual half of the audit down with it, even though
    two other vendor keys were sitting right there (2026-08-06).
    """
    import base64
    b64 = base64.standard_b64encode(png_bytes).decode()
    body = {
        "model": model,
        "messages": [{"role": "user", "content": [
            {"type": "image_url",
             "image_url": {"url": f"data:image/png;base64,{b64}"}},
            {"type": "text", "text": prompt}]}],
        # Same cap and same honesty as the Anthropic branch: 2000 truncated
        # two reviews mid-sentence in one round, and this is the path that
        # runs precisely when the primary is out of credit.
        "max_completion_tokens": 6000,
    }
    data = poster(url, body, headers={"Authorization": f"Bearer {key}"})
    u = data.get("usage") or {}
    _meter("vision", model, u.get("prompt_tokens"), u.get("completion_tokens"))
    choices = data.get("choices") or []
    first = choices[0] if choices else {}
    text = ((first.get("message") or {}).get("content") or "").strip()
    if not text:
        raise HttpError(f"empty completion from {model}")
    if first.get("finish_reason") == "length":
        text += ("\n\n(review TRUNCATED at the token cap \u2014 the findings "
                 "below the cut were lost)")
    return text


#: The chart VISION voice runs Sonnet first (Vincent, 2026-08-08, cost
#: arbitration): judging pixels against a written standard does not need
#: the deep model, and four voices cross-check each other anyway. Fable
#: stays the fallback, and keeps the TEXT products where depth pays.
CHART_VISION_MODELS = ("claude-sonnet-5", "claude-fable-5")


def chart_review(png_path: Path, *, client=None,
                 models: tuple = CHART_VISION_MODELS,
                 env: "dict | None" = None, poster=post_json,
                 findings: "str | None" = None, kind: str = "") -> str:
    """Vision review of the day's plan-chart PNG. Never raises.

    A PANEL, not a fallback chain (Vincent, 2026-08-07: *"pourquoi sur le
    chart Grok ne tourne pas ? c'est souvent lui qui donne les feedbacks
    traders et lecteurs les plus pertinents"*). Every text product gets
    every available voice; the charts got the FIRST one that answered, so
    Grok — the trader's eye — never saw a chart at all as long as Fable
    worked. Each vendor now reviews the image and every review is kept.

    Inside Anthropic the model list stays a fallback (Fable, then Sonnet):
    two models of one provider are not two voices.
    """
    import base64
    import os
    env = env if env is not None else dict(os.environ)
    # THE REGISTER TRAVELS HERE TOO. It reached the text reviewers only,
    # and the vision ones are exactly who filed the dropped stop label
    # twice as NEW \u2014 the regression the feedback exists to name.
    reg = open_findings() if findings is None else findings
    # NAME THE PRODUCT. The lens describes both and the reviewer had to
    # guess which image it was holding; one of three guessed wrong every
    # time, and its two lowest scores were entirely that.
    which = {"agent": ("\n\nCE CHART EST LE CHART D'AGENT (le LIVRE) : il "
                       "montre ce qui est PORTÉ, plusieurs cartes possibles, "
                       "pas de structure marché, pas de zone de non-trade, "
                       "pas de plan. Les pastilles portent l'ÉTAT et le CÔTÉ.\n"),
             "brief": ("\n\nCE CHART EST LE CHART DE BRIEF : il montre la "
                       "structure marché et les DEUX branches conditionnelles "
                       "du plan. Il n'y a ni position portée, ni pastille "
                       "d'état, ni livre — ne les réclame pas.\n")}.get(kind, "")
    prompt = CHART_PROMPT + which + REGISTRE + (
        ("\n\n---\nCONSTATS DEJA ENREGISTRES : un constat marque corrige que "
         "tu vois REVENIR est une REGRESSION, cite son ID.\n" + reg)
        if reg else "")
    out, last = [], None
    try:
        png_bytes = Path(png_path).read_bytes()
        b64 = base64.standard_b64encode(png_bytes).decode()
        if client is None and env.get("ANTHROPIC_API_KEY"):
            import anthropic
            client = anthropic.Anthropic()
        for model in (models if client is not None else ()):
            try:
                resp = client.messages.create(
                    # 2000 truncated two chart reviews mid-sentence in one
                    # round: no score, no REGISTRE block, and no error —
                    # the findings were simply lost and the register never
                    # heard about them. A vision review costs one call; a
                    # silently amputated one costs a round.
                    model=model, max_tokens=6000,
                    # Prompt caching (2026-08-10): the image used to come
                    # FIRST, so the varying bytes sat ahead of the shared
                    # prompt and nothing ever cache-hit. The prompt+register
                    # now live in a cached system block; only the image
                    # varies across the run's charts.
                    system=[{"type": "text", "text": prompt,
                             "cache_control": {"type": "ephemeral"}}],
                    messages=[{"role": "user", "content": [
                        {"type": "image", "source": {
                            "type": "base64", "media_type": "image/png",
                            "data": b64}},
                        {"type": "text", "text": "Ta revue."}]}],
                )
                u = getattr(resp, "usage", None)
                _meter("vision", model,
                       getattr(u, "input_tokens", 0),
                       getattr(u, "output_tokens", 0),
                       cache_read=getattr(u, "cache_read_input_tokens", 0),
                       cache_write=getattr(u, "cache_creation_input_tokens", 0))
                text = "".join(b.text for b in resp.content
                               if getattr(b, "type", "") == "text").strip()
                if getattr(resp, "stop_reason", "") == "max_tokens":
                    # SAY SO. A truncated review reads like a complete one
                    # that happened to find fewer things.
                    text += ("\n\n(review TRUNCATED at the token cap — the "
                             "findings below the cut were lost)")
                if text:
                    out.append(f"[{model}]\n{text}")
                    break          # two models of one provider are one voice
            except Exception as e:  # noqa: BLE001 — try the fallback model
                last = e
        # EVERY other vision-capable key, as its own voice — not as a
        # substitute for the first one that happened to answer.
        for label, url, key_env, model_env, default in (
                ("gemini", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                 "GEMINI_API_KEY", "OI_GEMINI_MODEL", GEMINI_MODEL),
                ("grok", "https://api.x.ai/v1/chat/completions",
                 "XAI_API_KEY", "OI_XAI_MODEL", XAI_MODEL)):
            if not env.get(key_env):
                continue
            model = env.get(model_env, default)
            try:
                out.append(f"[{label}:{model}]\n" + _vision_compat_call(
                    png_bytes, prompt, url=url, key=env[key_env],
                    model=model, poster=poster))
            except Exception as e:  # noqa: BLE001 — one vendor never kills it
                last = e
                out.append(f"[{label}:{model}]\n(review failed: "
                           f"{type(e).__name__}: {str(e)[:200]}"
                           f"{_billing_hint(e)})")
        if not out:
            return (f"(chart review failed: {type(last).__name__}: "
                    f"{str(last)[:200]}{_billing_hint(last)})")
        # A missing PRIMARY is an operator problem, not a quiet gap.
        if last is not None and not any(o.startswith("[claude")
                                        for o in out):
            out.append(f"(anthropic vision unavailable: "
                       f"{type(last).__name__}{_billing_hint(last)})")
        return "\n\n".join(out)
    except Exception as e:  # noqa: BLE001 — a chart review never kills the panel
        return (f"(chart review failed: {type(e).__name__}: "
                f"{str(e)[:200]}{_billing_hint(e)})")


#: Au-delà de ce budget de sortie, le SDK Anthropic REFUSE une requête
#: non-streamée : il estime la durée à partir de `max_tokens` et lève
#: `ValueError: Streaming is required for operations that may take longer
#: than 10 minutes`. Trouvé le 2026-08-23 en montant le gate QA de 16 000
#: à 24 000 jetons — les trois morceaux du diff sont revenus « GATE
#: INDISPONIBLE », donc un correctif censé rendre l'instrument capable de
#: juger l'a rendu incapable d'appeler.
STREAM_ABOVE_TOKENS = 16_000


def _anthropic_call(prompt: str, brief: str, *, client=None,
                    models: tuple = ANTHROPIC_MODELS,
                    max_tokens: int = 8000) -> str:
    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    last = None
    for model in models:
        try:
            kw = dict(
                # 1200 starved thinking models; 4000 still returned an empty
                # tactical review from BOTH models (2026-08-02) — reasoning
                # can consume the whole budget before any text.
                model=model, max_tokens=max_tokens,
                # Prompt caching (2026-08-10, platform email): the lens prompt
                # is byte-identical across the assets/products one run reviews
                # — later calls read it at 0.1x. Below the model's cacheable
                # minimum the marker silently no-ops (harmless).
                system=[{"type": "text", "text": prompt,
                         "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": brief}],
            )
            # LE STREAMING N'EST PAS UN CONFORT ICI, C'EST UNE EXIGENCE DU
            # SDK au-delà de STREAM_ABOVE_TOKENS. Le chemin non-streamé
            # reste celui du panel (8 000) : ne pas changer ce qui marche
            # pour ce qui n'en a pas besoin.
            if max_tokens > STREAM_ABOVE_TOKENS and hasattr(
                    client.messages, "stream"):
                with client.messages.stream(**kw) as stream:
                    resp = stream.get_final_message()
            else:
                resp = client.messages.create(**kw)
            u = getattr(resp, "usage", None)
            _meter("text", model,
                   getattr(u, "input_tokens", 0),
                   getattr(u, "output_tokens", 0),
                   cache_read=getattr(u, "cache_read_input_tokens", 0),
                   cache_write=getattr(u, "cache_creation_input_tokens", 0))
            text = "".join(b.text for b in resp.content
                           if getattr(b, "type", "") == "text").strip()
            if text:
                return f"[{model}]\n{text}"
            # VIDE N'EST PAS UNE PANNE SILENCIEUSE. Le repli coûte 3-5x
            # et personne ne savait POURQUOI il se déclenchait : la
            # cause était avalée avec l'exception. Elle s'imprime.
            print(f"!! {model} a répondu VIDE (raisonnement au-delà du "
                  f"budget de {max_tokens} jetons) — repli sur le suivant")
        except Exception as e:  # noqa: BLE001 — try the fallback model
            print(f"!! {model} a échoué ({type(e).__name__}: "
                  f"{str(e)[:160]}) — repli sur le suivant")
            last = e
    if last:
        raise last
    return "(empty response from all models)"


def _openai_compat_call(prompt: str, brief: str, *, url: str, key: str,
                        model: str, poster=post_json) -> str:
    body = {
        "model": model,
        "messages": [{"role": "system", "content": prompt},
                     {"role": "user", "content": brief}],
        # OpenAI's newer models reject max_tokens; xAI accepts either.
        # 8000, same as Anthropic: 4000 starved reasoning models before any
        # text (2026-08-02 empty-review incident; Gemini thinks by default).
        "max_completion_tokens": 8000,
    }
    try:
        resp = poster(url, body, headers={"Authorization": f"Bearer {key}"},
                      timeout=120)
    except HttpError as e:
        # Only a 400 means "this endpoint wants max_tokens instead" — a 429/
        # 5xx/timeout retried with different params would mask the real error
        # (audit 2026-08-03: the first exception body carried the actual
        # diagnosis and was discarded).
        if "400" not in str(e):
            raise
        body.pop("max_completion_tokens")
        body["max_tokens"] = 8000
        resp = poster(url, body, headers={"Authorization": f"Bearer {key}"},
                      timeout=120)
    u = resp.get("usage") or {}
    _meter("text", model, u.get("prompt_tokens"), u.get("completion_tokens"))
    choices = resp.get("choices") or []
    msg = (choices[0].get("message") or {}) if choices else {}
    text = msg.get("content")
    if not text:
        # Surface WHY instead of crashing on None.strip() downstream.
        raise RuntimeError(
            f"empty completion from {model} "
            f"(finish_reason={choices[0].get('finish_reason') if choices else 'no choices'}, "
            f"usage={resp.get('usage')})")
    return text


#: The weekly 10x pass (Vincent, 2026-08-08: "go pour la proposition
#: weekly 10x… cela va alimenter le backlog d'idées pour le round 2").
#: The product lenses hunt defects and converge on zero; this lens asks
#: the OTHER question, once a week, and its output is an IDEA QUEUE for
#: the round-2 boundary — never a mid-round change. One idea per voice
#: per product: forced scarcity is what makes it a lever and not a list.
TENX_PROMPT = (
    "Tu es un {role} exigeant. Voici le {product} du jour d'un système de "
    "briefs BTC/ETH pour UN swing trader (calibration en cours, aucun "
    "capital engagé). NE LISTE AUCUN défaut de forme — d'autres passes "
    "s'en chargent. Réponds à UNE question : qu'est-ce qui rendrait ce "
    "produit 10x PLUS PRÉCIEUX pour ce trader ? UNE seule idée, la plus "
    "forte — pas une liste. Donne : l'idée en une phrase ; POURQUOI c'est "
    "10x (le mécanisme, pas l'adjectif) ; ce que ça coûte (données, "
    "complexité, risque) ; comment on saurait qu'elle marche. Les idées "
    "partent dans une file pré-enregistrée pour le round 2 — vise "
    "structurel, pas cosmétique. 150 mots max, en français."
)

#: (glob, product label, reviewer role) — the artefacts the pass reads.
TENX_PRODUCTS = (
    ("????-??-??-BTC.md", "SWING BRIEF (le produit phare)",
     "trader swing qui paie cher un edge"),
    ("????-??-??-BTC-checkin.md", "CHECK-IN quotidien ($0, jours calmes)",
     "lecteur pressé qui décide en 5 secondes"),
    ("????-??-??-dashboard.md", "DASHBOARD hebdomadaire (états + mesure)",
     "investisseur qui audite un système de trading"),
)


def run_tenx(briefs_dir: Path, env: dict, reviewers_fn=None,
             date: "str | None" = None) -> "Path | None":
    """One 10x question per product per voice; output = an ideas file.

    No REGISTRE block, no findings ingest, no delta chain: ideas are not
    defects, and folding them into the defect register would put them in
    front of reviewers as "things to re-file". The file is read by the
    Friday ritual and folded into the round-2 queue by hand — a queue is
    curated, a register is enforced, and this is a queue.
    """
    from datetime import datetime, timezone
    date = date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    voices = (reviewers_fn or reviewers)(env)
    if not voices:
        print("tenx: no reviewer key present")
        return None
    out = [f"# 10x pass — {date}", ""]
    asked = 0
    for glob, label, role in TENX_PRODUCTS:
        cands = sorted(briefs_dir.glob(glob))
        if not cands:
            out += [f"## {label}", "", "(no artefact)", ""]
            continue
        text = cands[-1].read_text(encoding="utf-8")
        prompt = TENX_PROMPT.format(role=role, product=label)
        out += [f"## {label} — {cands[-1].name}", ""]
        for name, fn in voices:
            try:
                out += [f"### {name}", "", fn(prompt, text), ""]
                asked += 1
            except Exception as e:  # noqa: BLE001 — one voice, not the pass
                out += [f"### {name}", "", f"(failed: {type(e).__name__}: "
                        f"{str(e)[:200]})", ""]
    path = briefs_dir / f"{date}-tenx.md"
    try:
        path.write_text("\n".join(out), encoding="utf-8")
    except OSError:
        path = None
    print("\n".join(out))
    print(f"tenx: {asked} idea call(s); ideas feed the idea queue "
          f"(docs/BACKLOG.md), never a mid-version change")
    return path


def reviewers(env: dict, *, models: tuple = ANTHROPIC_MODELS) -> list:
    """[(label, callable(prompt, brief) -> str)] from the keys present.
    `models` picks the Anthropic fallback ORDER — daily panel default is
    Sonnet-first (cost); pass FRONTIER_ANTHROPIC_MODELS for comex/research
    consult rounds and the 10x pass (Fable-first, judgment/ideation)."""
    out = []
    if env.get("ANTHROPIC_API_KEY"):
        out.append(("claude", lambda p, b: _anthropic_call(p, b, models=models)))
    # ChatGPT cut 2026-08-02 (Vincent: "coupons pour l'instant") — the key
    # is valid but the account has no API credits; configured-but-failing
    # was the worst state. Re-enable with OI_PANEL_CHATGPT=1 once funded.
    if env.get("OPENAI_API_KEY") and env.get("OI_PANEL_CHATGPT") == "1":
        out.append(("chatgpt", lambda p, b: _openai_compat_call(
            p, b, url="https://api.openai.com/v1/chat/completions",
            key=env["OPENAI_API_KEY"], model=env.get("OI_OPENAI_MODEL", OPENAI_MODEL))))
    if env.get("GEMINI_API_KEY"):
        # Third voice (recommended 2026-08-02): real training-corpus
        # diversity, OpenAI-compatible endpoint, free tier covers our volume.
        out.append(("gemini", lambda p, b: _openai_compat_call(
            p, b,
            url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            key=env["GEMINI_API_KEY"],
            model=env.get("OI_GEMINI_MODEL", GEMINI_MODEL))))
    if env.get("XAI_API_KEY"):
        out.append(("grok", lambda p, b: _openai_compat_call(
            p, b, url="https://api.x.ai/v1/chat/completions",
            key=env["XAI_API_KEY"], model=env.get("OI_XAI_MODEL", XAI_MODEL))))
    return out


def latest_brief(briefs_dir: Path, asset: str,
                 product: str = "swing") -> "Path | None":
    if product == "agent":  # one book per run, both assets in it
        pattern = "*-agent.md"
    elif product == "dashboard":
        pattern = "*-dashboard.md"
    elif product == "checkin":
        pattern = f"*-{asset}-checkin.md"
    elif product == "swing":
        pattern = f"*-{asset}.md"
    else:
        pattern = f"*-{asset}-tactical.md"
    cands = sorted(p for p in briefs_dir.glob(pattern)
                   if "-panel-" not in p.name        # never panel the panel
                   and (product == "agent" or "-agent" not in p.name)
                   and (product == "dashboard" or "-dashboard" not in p.name)
                   and (product == "checkin" or "-checkin" not in p.name))
    return cands[-1] if cands else None


#: The register of open findings — fed back to the reviewers so a repeat is
#: named a REGRESSION by them, not re-filed by me as if it were new
#: (2026-08-07: the same wall finding reached its sixth round unanswered).
FINDINGS = Path(__file__).resolve().parent.parent / "docs" / "PANEL-FINDINGS.md"


def open_findings(path=FINDINGS, limit: int = 9000) -> str:
    """The register's OPEN sections **and its FIXED ones**, verbatim.

    Feeding the open rows alone left the loop blind exactly where it hurts:
    the open list is empty when everything has a verdict, so a reviewer has
    no ID to cite and a reappearance comes back labelled `NEW` — which is
    how a fix that BROKE something (a stop label dropped as a duplicate,
    2026-08-07) was filed twice as a new finding instead of once as a
    regression. A closed row is the only thing a regression can be measured
    against, so the closed rows travel too, under a header that says what
    to do with them.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    open_, fixed, mode = [], [], None
    for line in text.splitlines():
        if line.startswith("## "):
            mode = ("open" if line.startswith("## Open")
                    else "fixed" if line.startswith("## Fixed") else None)
            # `## Open \u2014 chart` says WHICH product a row belongs to; merged
            # under one generic header, four products' rows become one
            # untitled pile with four repeated table headers.
            if mode == "open":
                open_.append(line)
            continue
        if mode == "open":
            open_.append(line)
        elif mode == "fixed" and line.startswith("| ") \
                and not line.startswith(("| ID", "|---")):
            fixed.append(line)
    out = list(open_)
    if fixed:
        out += ["", "## Fixed \u2014 SI TU REVOIS UN DE CES CONSTATS, cite son "
                "ID avec le statut `regression`. Les plus RECENTS d'abord.",
                "| ID | Constat | Corrige | Test |", "|---|---|---|---|"]
        # NEWEST FIRST, BY ID, AND ROUND-ROBIN ACROSS FAMILIES. Reversing
        # the table assumed it was chronological; it is not \u2014 rows are
        # inserted wherever their section sits, so the cap below cut
        # exactly the rows just shipped, which are the ones a regression
        # would hit. IDs carry the order (`V-71` is newer than `V-09`), and
        # interleaving the families keeps the newest chart, agent, check-in
        # and brief rows all inside the budget instead of letting one
        # family spend it.
        import re as _re
        fams: dict = {}
        for row in fixed:
            m = _re.match(r"\|\s*\*{0,2}([A-Z]+)-(\d+)", row)
            fams.setdefault(m.group(1) if m else "?", []).append(
                (int(m.group(2)) if m else -1, row))
        for rows in fams.values():
            rows.sort(key=lambda r: -r[0])
        while any(fams.values()):
            for rows in fams.values():
                if rows:
                    out.append(rows.pop(0)[1])
    return "\n".join(out)[:limit]


def run_panel(brief_md: str, env: dict, *, reviewers_fn=reviewers,
              previous: "str | None" = None, context: str = CONTEXT,
              diagnostic: bool = False, personas: bool = True,
              findings: "str | None" = None) -> str:
    """One brief -> consolidated panel markdown. Failures per reviewer are
    reported, never raised — a panel must not break on one vendor."""
    revs = reviewers_fn(env)
    if not revs:
        return "(no reviewer API key available)"
    # Manual-protocol equivalence: several vendors -> same prompt to each;
    # single vendor -> persona diversity stands in for vendor diversity.
    # Diagnostic runs (--vendors) stay at ONE call per vendor: the persona
    # fan-out tripled the API cost of a wiring check (probe 2026-08-03,
    # 3× Gemini 429s where one would have answered the question).
    if not personas:
        # The agent product's lens IS the whole prompt: appending HYBRID
        # would ask a position book for data-integrity bugs and copywriting
        # scores it has no business answering.
        jobs = [(label, "") for label, _ in revs]
    elif len(revs) > 1 or diagnostic:
        jobs = [(label, HYBRID) for label, _ in revs]
    else:
        jobs = [(f"{revs[0][0]} · {name}", prompt) for name, prompt in PERSONAS]
    callers = dict(revs)
    if previous:
        brief_md = (brief_md + "\n\n---\nPANEL PRECEDENT (deja traite — ne "
                    "repete que ce qui reste vrai ou ce qui est NOUVEAU, et "
                    "note en une ligne ce qui s'est ameliore) :\n"
                    + previous[:6000])
    reg = open_findings() if findings is None else findings
    if reg:
        brief_md += (
            "\n\n---\nCONSTATS DEJA ENREGISTRES (registre du projet). "
            "Deux consignes : (1) un constat de cette liste que tu retrouves "
            "n'est pas une nouveaute — cite son ID et dis s'il a EMPIRE, "
            "stagne, ou est partiellement traite ; (2) un constat marque "
            "corrige que tu vois REVENIR, signale-le comme REGRESSION en "
            "tete de ta reponse.\n" + reg)
    out = []
    for label, prompt in jobs:
        vendor = label.split(" · ")[0]
        try:
            text = callers[vendor](context + prompt + REGISTRE, brief_md)
            out.append(f"## {label}\n\n{text.strip()}\n")
        except Exception as e:  # noqa: BLE001 — one vendor never kills the panel
            out.append(f"## {label}\n\n(review failed: {type(e).__name__}: "
                       f"{str(e)[:400]})\n")
    return "\n".join(out)


def journal_usage(*, round_id: str, path=None, now_ts=None) -> "dict | None":
    """One metrics row per panel round: what the review cost in TOKENS.

    Rides the SAME journal as the products (`product: "panel"`), because
    the budget question is one question — and a second journal would be the
    twin-drift defect this project keeps paying for.

    `cost_usd` is deliberately absent, not zero: `openinterests.cost` has
    rates for the two Claude models the pipeline generates with and for
    nothing else, and a made-up dollar figure on the cap line is worse than
    an honest volume. Never raises — accounting must not break a review.

    IT DRAINS THE METER. The tokens belong to the round that spent them;
    left in place they would ride the next round too, and a process running
    two rounds would count the first one's twice. `path=None` resolves the
    journal at CALL time — a default argument is bound at import and cannot
    be redirected, which is how a test run wrote five kilobytes of
    fabricated panel rows into the real journal.
    """
    if not USAGE:
        return None
    # `OI_METRICS_PATH` before the constant: the panel is a standalone
    # process, and this is the seam a caller (or a test) redirects it with.
    # Nothing else would have caught the pollution — two tests import this
    # module by two different routes, so they hold two module objects and
    # patching one leaves the other writing the real journal.
    path = Path(os.environ.get("OI_METRICS_PATH") or METRICS) \
        if path is None else path
    stamp = datetime.fromtimestamp(now_ts, timezone.utc) if now_ts else \
        datetime.now(timezone.utc)
    row = {"ts": stamp.strftime("%Y-%m-%dT%H:%MZ"), "product": "panel",
           "round": round_id, "calls": len(USAGE),
           "tokens_in": sum(u["in"] for u in USAGE),
           "tokens_out": sum(u["out"] for u in USAGE),
           "models": sorted({u["model"] for u in USAGE})}
    try:
        import json
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError:
        pass
    USAGE.clear()
    return row


def main(argv=None, *, env=None, briefs_dir=BRIEFS, reviewers_fn=None,
         chart_review_fn=chart_review, today: "str | None" = None,
         metrics_path=None, round_id: "str | None" = None) -> int:
    """`today` overrides the UTC date the run reviews — a seam, so tests
    state their own day instead of depending on the wall clock (the class
    of flake found this morning: an assertion that only held on the day it
    was written)."""
    # `reviewers_fn` defaults via a None sentinel resolved HERE, not in
    # the signature: a signature default binds the module's `reviewers`
    # at DEF time, so a test monkeypatching `panel.reviewers` would be
    # silently ignored by the --tenx model-order check below (identity
    # against a stale reference). Resolving in the body reads the
    # CURRENT global, same object real callers get either way.
    is_default = reviewers_fn is None
    reviewers_fn = reviewers_fn or reviewers
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", default=None)
    ap.add_argument("--products", default="swing,tactical",
                    help="comma list (swing,tactical) — the runners scope to "
                         "their own product; marker runs review everything")
    ap.add_argument("--vendors", default=None,
                    help="comma list (claude,chatgpt,grok,gemini) — diagnostic "
                         "runs: restricts reviewers, ONE call per vendor, "
                         "skips panel-file persistence")
    ap.add_argument("--date", default=None,
                    help="review the artefacts of THIS UTC day instead of "
                         "today's — the manual escape hatch, since the run "
                         "otherwise refuses anything but the day's output")
    ap.add_argument("--tenx", action="store_true",
                    help="the weekly 10x pass: one idea per voice per "
                         "product, into briefs/{date}-tenx.md — an ideas "
                         "queue for the round-2 boundary, not a review")
    args = ap.parse_args(argv)
    # LA COUPURE DU 2026-08-16, PAR DESTINATION (roadmap v4 phase 0a,
    # docs/PRODUIT-ROADMAP.md). Le cran zéro coupait la génération au seuil
    # de `_run_asset` — mais le panel est un AUTRE processus, et ses quatre
    # chemins d'appel (auto-panel 06:30 sous `if true`, passe 10x du
    # vendredi, auto-panel tactical 13:00, marqueur panel.yml) ne portaient
    # aucun garde : treize jours de rounds payés contre une décision de
    # coupure. Le garde vit ICI, au seuil de la dépense, pour la même
    # raison que `wrap_send` : un site d'appel ajouté demain est couvert
    # sans que personne y pense. Il tombe seul à la sortie du shadow
    # (les deux exports retirés des runners), rien d'autre à retirer.
    #
    # UN PROCESSUS RÉEL LIT AUSSI LA DÉCISION DANS LE DÉPÔT (constat de la
    # revue de code sur la première version) : les exports vivent dans les
    # runners, et panel.yml ne charge que `.env` — l'environnement seul
    # laissait donc le canal marqueur payer, sur le seul chemin qui
    # n'hérite pas. `env is None` distingue le vrai CLI (os.environ) d'un
    # env INJECTÉ par un test ou un appelant, qui reste souverain.
    cli_process = env is None
    env = dict(os.environ) if env is None else env
    if shadow.zero_cost(env) or (cli_process
                                 and shadow.zero_armed_in_runners(REPO)):
        print("panel: coupé — OI_SHADOW_ZERO (décision du 2026-08-16). "
              "Aucun appel vendeur, aucun fichier de panel écrit.")
        return 0
    if args.tenx:
        # The ideas pass keeps Fable first (frontier/ideation, not
        # volume defect-hunting) — only when the caller left the
        # default reviewer wiring in place (an explicit reviewers_fn,
        # fake or real, is never overridden here).
        tenx_fn = (reviewers_fn if not is_default else
                  (lambda e: reviewers(e, models=FRONTIER_ANTHROPIC_MODELS)))
        run_tenx(briefs_dir, env, tenx_fn, date=args.date)
        return 0
    if args.vendors:
        keep = {v.strip().lower() for v in args.vendors.split(",") if v.strip()}
        base_fn = reviewers_fn
        reviewers_fn = lambda e: [r for r in base_fn(e) if r[0] in keep]  # noqa: E731
    assets = [a.strip().upper() for a in
              (args.assets or env.get("OI_ASSETS") or "BTC,ETH").split(",") if a.strip()]
    products = [p.strip().lower() for p in args.products.split(",") if p.strip()]
    date = args.date or today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    print(f"# Panel automatique · {date}\n")
    for asset in assets:
        for product in products:
            # Per-product suffix keeps the delta chains separate: a tactical
            # review must diff against the previous TACTICAL round.
            if product in ("agent", "dashboard"):
                suffix = product
                if asset != assets[0]:
                    continue  # one per run, reviewed once
            elif product == "checkin":
                suffix = f"{asset}-checkin"
            else:
                suffix = f"{asset}" if product == "swing" else f"{asset}-tactical"
            path = latest_brief(briefs_dir, asset, product=product)
            if path is None:
                print(f"# {asset} · {product}\n\n(no brief found)\n")
                continue
            # EVERY product is reviewed only on the day it was produced.
            # Reviewing yesterday's copy wastes a round and pollutes the
            # delta chain with findings about an artefact the reader has
            # already moved past. This guard first covered only the derived
            # products, which reopened the hole for swing the moment the
            # runner's glob was removed — the same coherence miss the
            # defect review named that morning (2026-08-07).
            if not path.name.startswith(date):
                print(f"# {asset} · {product}\n\n(nothing produced today)\n")
                continue
            prior_panels = sorted(briefs_dir.glob(f"*-panel-{suffix}.md"))
            previous = (prior_panels[-1].read_text(encoding="utf-8")
                        if prior_panels else None)
            print(f"# {asset} · {product} — {path.name}"
                  + (f" (delta vs {prior_panels[-1].name})" if prior_panels else "")
                  + "\n")
            if product in ("agent", "checkin", "dashboard"):
                # EVERY vendor, same lens (Vincent 2026-08-06: "je veux un
                # retour du panel sur les 3 IA"). My cost argument was
                # wrong-headed: vendor divergence is exactly where the
                # signal lives — Gemini scored the brief's copywriting 4/5
                # the same day Fable and Grok scored it 3/5. Three reviews
                # of a dozen lines cost about 6 cents.
                result = run_panel(
                    path.read_text(encoding="utf-8"), env,
                    reviewers_fn=reviewers_fn,
                    previous=previous,
                    context={"agent": AGENT_PROMPT,
                             "dashboard": DASHBOARD_PROMPT}.get(
                                 product, CHECKIN_PROMPT),
                    diagnostic=bool(args.vendors), personas=False)
            else:
                result = run_panel(
                    path.read_text(encoding="utf-8"), env,
                    reviewers_fn=reviewers_fn, previous=previous,
                    context=CONTEXT if product == "swing" else CONTEXT_TACTICAL,
                    diagnostic=bool(args.vendors))
            # The text reviewers never SEE the PNG the reader sees — one
            # vision pass per chart covers the visual layer too. The agent
            # book is ONE message carrying one chart PER ASSET, named
            # "{date}-{ASSET}.agent.png": `path.with_suffix(".png")` looked
            # for "{date}-agent.png", which never existed, so the trading
            # agent's charts went unreviewed from the day they shipped
            # (found 2026-08-07 while making every product reviewed).
            if not args.vendors:
                # THE BOOK'S CHART BELONGS TO THE DASHBOARD since the
                # split (2026-08-07): it is state, it ships with the state,
                # and it is drawn on the day the dashboard goes out. Left
                # on the `agent` product it would have been reviewed six
                # days a week against a glob that is now always empty.
                pngs = (sorted(briefs_dir.glob(f"{date}-*.agent.png"))
                        if product == "dashboard"
                        else [] if product == "agent"
                        else [p for p in [path.with_suffix(".png")]
                              if p.exists()])
                for png in pngs:
                    tag = ("chart" if len(pngs) == 1
                           else f"chart · {png.name.split('-')[-1].split('.')[0]}")
                    # WHICH CHART IS THIS. `CHART_PROMPT` describes both
                    # products and left the reviewer to infer which one it
                    # was looking at. Two of three inferred it; Grok judged
                    # the BRIEF charts against the AGENT standard and gave
                    # them 2/5 for missing a state pill and for showing a
                    # plan — both of which are the brief chart's whole job
                    # (round 13). The image now says what it is.
                    kind = ("agent" if png.name.endswith(".agent.png")
                            else "brief")
                    result += (f"\n## {tag}\n\n"
                               + chart_review_fn(png, kind=kind) + "\n")
            print(result)
            if args.vendors:
                continue  # diagnostic run — never pollute the delta chain
            try:  # persist for the next round's delta review
                (briefs_dir / f"{date}-panel-{suffix}.md").write_text(
                    result, encoding="utf-8")
            except OSError:
                pass
    # WHAT THE ROUND COST, in the journal the budget line reads. A
    # diagnostic run meters too, and so does a preview: they spend real
    # tokens against the same cap. `round_id` is what tells them apart — a
    # preview passes its own, so its spend is counted and still
    # distinguishable from the scheduled round of the same day.
    # THROUGH `env`, not the process environment: this function takes an
    # injectable env and every other lookup honours it, so reading
    # `os.environ` here would make the seam a half-seam.
    journal_usage(round_id=round_id or date,
                  path=metrics_path or env.get("OI_METRICS_PATH"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
