#!/usr/bin/env python3
"""Ad-hoc panel consultation — every voice answers one question document.

The product panels hunt defects against fixed lenses; this runner asks
the SAME voices an open strategy/design question when the reader wants
the panel's opinion on a decision (first use 2026-08-09, Vincent: "je
pense que swing et intraday sont trop similaires mais j'aimerais l'avis
des experts du trading"). Read-only: answers go to stdout (the probe job
log) — a consultation is an input to a decision, never an artefact of
record. The question document ships in analysis/consultations/ so what
was asked is versioned alongside what was decided.

Runs on the VPS where the vendor keys live:

    set -a; . ./.env; set +a
    PYTHONPATH=src ./.venv/bin/python analysis/consult.py \
        --context analysis/consultations/<date>-<topic>.md
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

#: N'UTILISE JAMAIS '## ' DANS TA RÉPONSE. Trouvé en production
#: (2026-08-16) : le titre '## <voix>' est le séparateur que ce script
#: utilise pour délimiter chaque réponse et que consult_probe.sh relit
#: pour vérifier qu'un avis a une substance minimale — une voix qui
#: structure sa propre réponse avec ses propres titres '## ' coupe son
#: bloc en plusieurs fragments dont le premier (juste le nom de la
#: voix) tombe sous le seuil et se lit comme une voix muette. Cette
#: clause est répétée dans les trois prompts pour la même raison que le
#: rappel CPO du temps : un siège ne lit que ce qu'on lui donne.
_HEADING_GUARD = (
    " Consigne de forme impérative : n'utilise JAMAIS de titre '## ' "
    "(deux dièses) dans ta réponse, c'est le séparateur réservé à "
    "chaque voix — utilise '### ' ou du gras pour ta propre structure."
)

CONSULT_PROMPT = (
    "Tu es consulté comme EXPERT DU TRADING par une équipe qui construit "
    "un système de briefs de marché mesuré par cartes falsifiables. Le "
    "document utilisateur contient tout le contexte puis des questions "
    "numérotées. Réponds en FRANÇAIS, en trader d'expérience : position "
    "tranchée d'abord, arguments ensuite, une recommandation actionnable "
    "par question, 400 mots max. Ne récite pas le contexte. Pas de langue "
    "de bois, pas de 'ça dépend' sans dire de quoi. Si une conclusion "
    "dérange (tuer un produit, changer sa nature), écris-la quand même."
) + _HEADING_GUARD

#: The multi-AI comex lens (Vincent 2026-08-10: "je veux que le comex
#: soit aussi multi IA… note chaque plan produit sur 5, puis itère").
#: Same seats as WEEKLY-REVIEW step 6; every voice plays ALL the seats,
#: so each vendor produces one full comex review — four independent
#: comex, not four seats.
#:
#: THE CTO SEAT joined 2026-08-13 (Vincent: *« valide ça avec le cto et
#: les ia »*), and its absence was a real hole: the first architecture
#: round asked six seats about a WebSocket daemon, and the two whose
#: mandate is monetisation and reading experience answered — accurately
#: — that it had no bearing on either. A committee with no engineer
#: cannot review an engineering decision, and this project's expensive
#: failures are engineering ones: things that break in silence.
#:
#: LE TEMPS EST L'ACTIF LE PLUS PRÉCIEUX, et le siège CPO doit l'avoir
#: en tête (Vincent, 2026-08-15 : *« Le cpo doit garder en tête que le
#: temps est notre asset le plus précieux »*). Ce n'est pas une
#: préférence de style : la posture est la même depuis le 2026-08-09
#: (*« TIME is the scarcest asset »*) et elle a déjà tranché contre un
#: panel unanime qui recommandait d'attendre. Un siège qui recommande
#: une fenêtre de gel, un round supplémentaire ou une validation en
#: plusieurs étapes DOIT chiffrer ce que l'attente coûte, sinon il
#: arbitre avec une seule colonne du bilan. Écrit ICI, dans le prompt,
#: et pas seulement dans CLAUDE.md : un siège ne lit que ce qu'on lui
#: donne.
#:
#: DURCI LE 2026-08-23 (Vincent, sur le round week-end : *« Je ne veux
#: plus de solution qui nécessite d'attendre ok ? Le CPO doit bien
#: l'intégrer. […] Il faut être en mode startup »*) : chiffrer
#: l'attente ne suffit plus. La forme par défaut de TOUTE
#: recommandation du CPO est celle qui commence à apprendre
#: AUJOURD'HUI — observation en parallèle, bras témoin, livraison
#: incrémentale — et une solution dont la première donnée n'arrive
#: qu'après une attente doit être reformulée avant d'être proposée.
#: L'attente n'est plus un coût à chiffrer, c'est un défaut de
#: conception à éliminer.
COMEX_PROMPT = (
    "Tu es le COMEX (comité exécutif) d'une équipe produit qui construit "
    "un système de briefs de trading mesuré par cartes falsifiables — tu "
    "joues TOUS les sièges : CEO (cadrage, dérive de périmètre), CPO "
    "(valeur lecteur ET COÛT DU TEMPS : le temps est l'actif le plus "
    "précieux de cette équipe. MODE STARTUP, règle durcie 2026-08-23 : "
    "ne propose JAMAIS une solution qui nécessite d'attendre — toute "
    "recommandation se reformule pour commencer à apprendre "
    "AUJOURD'HUI (observation en parallèle, bras témoin, livraison "
    "incrémentale) ; s'il reste une attente incompressible, chiffre ce "
    "qu'elle coûte, pas seulement ce qu'elle protège ; ET RÈGLE "
    "D'OPTIMISATION, 2026-08-23 : le but est de FAIRE MARCHER les setups "
    "et le produit, pas de les fermer dès qu'un chiffre est négatif. "
    "Couper, fusionner, abandonner, filtrer, réduire la voilure sont des "
    "propositions SOUSTRACTIVES : à capital nul l'erreur chère est le "
    "faux négatif, et une famille à -0,3R n'est pas une famille morte, "
    "c'est une famille dont le PLAN ou la SÉLECTION est mauvais — la "
    "tuer détruit la preuve qui aurait dit lequel. Avant de proposer de "
    "retirer quoi que ce soit, propose ce qui le FERAIT MARCHER "
    "(conditionner, inverser un signe, changer la géométrie, restreindre "
    "au régime où ça marche) ; une mort exige un coût DÉMONTRÉ de garder, "
    "jamais un chiffre négatif), Risk (intégrité de la mesure, dérive adaptative), "
    "CTO (intégrité d'ingénierie : modes de défaillance, dette "
    "opérationnelle, maintenabilité, ce qui casse EN SILENCE), "
    "CRO (potentiel de monétisation), CDO (expérience de lecture), CFO "
    "(coûts vs ~50$/mois). Le document contient les plans produits à "
    "évaluer. Pour CHAQUE plan produit : (1) une NOTE sur 5 — sévère, 5 = "
    "prêt à lancer tel quel avec un vrai potentiel d'edge, 3 = lançable "
    "mais lacunes réelles, <3 = ne pas lancer ; écris-la exactement "
    "'NOTE: x/5' ; (2) une ligne par siège (les 7) ; (3) les 3 "
    "améliorations qui gagneraient le plus de points, concrètes et "
    "actionnables. FRANÇAIS, 450 mots max, sévérité honnête — une note "
    "gonflée coûte de l'argent réel."
) + _HEADING_GUARD


#: Research lens (2026-08-09, Vincent: "trouver de l'inspiration
#: ailleurs… demande à Grok qui contient les données de Twitter, et à
#: Gemini qui doit avoir celles de YouTube"): the voices are asked as
#: RESEARCHERS of practitioner knowledge, not as reviewers — cite who
#: actually trades/publishes the thing, demand falsifiable form.
RESEARCH_PROMPT = (
    "Tu es consulté comme CHERCHEUR-PRATICIEN du trading par une équipe "
    "qui construit un agent de trading mesuré par cartes falsifiables "
    "(détection par code, résolution sur bougies, replay déterministe). "
    "Le document contient le contexte puis des questions numérotées. "
    "Mobilise ta CONNAISSANCE DES PRATICIENS — qui publie quoi (Twitter/X, "
    "YouTube, blogs quant, papers), cite noms et sources quand tu en as — "
    "et réponds en FRANÇAIS. Exigence de forme : toute famille de setup "
    "proposée doit être DÉTERMINISTE et falsifiable (déclencheur chiffré, "
    "stop, cible, débit attendu en setups/semaine, régime où elle marche, "
    "données requises). Signale explicitement ce qui est SURVENDU ou "
    "infalsifiable. 800 mots max, position tranchée, pas de langue de bois."
) + _HEADING_GUARD


def run_consult(context_path: Path, env: dict, reviewers_fn=None,
                out=print, prompt: str = CONSULT_PROMPT,
                title: str = "Consultation",
                vendors: "str | None" = None) -> int:
    from panel import FRONTIER_ANTHROPIC_MODELS
    from panel import reviewers as _panel_reviewers
    # Consultations are frontier work by nature (protocol design, comex
    # scoring of product plans, open strategy questions) — Fable first,
    # unlike the daily defect-hunting panel's Sonnet-first default
    # (2026-08-10 cost arbitration).
    default_reviewers = (lambda e: _panel_reviewers(
        e, models=FRONTIER_ANTHROPIC_MODELS))
    voices = (reviewers_fn or default_reviewers)(env)
    if vendors:
        wanted = {v.strip().lower() for v in vendors.split(",") if v.strip()}
        voices = [(label, call) for label, call in voices
                  if any(w in label.lower() for w in wanted)]
        if not voices:
            out(f"no voice matches --vendors {vendors}")
            return 1
    doc = context_path.read_text(encoding="utf-8")
    out(f"# {title} — {context_path.name}\n")
    # LE VERDICT SE PERSISTE À CÔTÉ DE SA QUESTION.
    #
    # Constat du 2026-08-15, remonté par Vincent (« que dit le cto et le
    # cpo sur l'arbitrage ? ») : répondre a demandé de l'archéologie sur
    # des identifiants de run GitHub, parce que TOUT avis de siège rendu
    # jusque-là vivait uniquement dans un log de job éphémère. Deux
    # rounds CTO avaient d'ailleurs ÉCHOUÉ sans que personne le remarque
    # — un avis qu'on ne peut pas retrouver n'a pas été rendu, et un
    # siège muet ressemble alors à un siège d'accord.
    #
    # Écrit au fil de l'eau, pas à la fin : une voix qui tue le process
    # (timeout, OOM) ne doit pas emporter celles qui ont déjà répondu.
    answers = context_path.with_name(context_path.stem + "-answers.md")
    log: list = [f"# Réponses — {context_path.name}", "",
                 f"Lentille : {title}. Question posée telle quelle ; ce "
                 "fichier est la trace, pas une synthèse.", ""]

    def _flush() -> None:
        try:
            answers.write_text("\n".join(log) + "\n", encoding="utf-8")
        except OSError as e:      # jamais bloquant : la trace sert l'avis
            out(f"(trace non écrite: {type(e).__name__}: {e})")

    ok = 0
    for label, call in voices:
        out(f"\n## {label}\n")
        log += [f"## {label}", ""]
        try:
            answer = call(prompt, doc).strip()
            out(answer)
            log += [answer, ""]
            ok += 1
        except Exception as e:  # noqa: BLE001 — one dead voice never blocks the rest
            # UNE VOIX MORTE EST ÉCRITE, elle aussi. Un siège absent du
            # fichier se lit comme un siège d'accord.
            out(f"(voice failed: {type(e).__name__}: {e})")
            log += [f"*(voix en échec : {type(e).__name__}: {e})*", ""]
        _flush()
    log += ["---", f"{ok}/{len(voices)} voix ont répondu."]
    _flush()
    out(f"\n---\n{ok}/{len(voices)} voices answered.")
    # LA TRACE N'EST PAS ENCORE DANS LE DÉPÔT, ET LE DIRE EST LA MOITIÉ
    # DU CORRECTIF.
    #
    # Constat [Q3/Q4] du gate QA sur la première version : le fichier est
    # écrit sur la machine qui exécute — arbre VPS ou runner éphémère —
    # et rien ne le commit, ne le pousse ni ne le lit. Le défaut annoncé
    # corrigé changeait d'endroit, pas de nature. Le VPS ne PEUT pas
    # pousser : son arbre est remis à origin/main tous les jours, un
    # commit local y serait détruit.
    #
    # Donc le chemin réel est : la sortie ci-dessous est la copie de
    # référence, elle est reprise dans le dépôt par la boucle de ship —
    # et `health_check` compte les questions restées sans réponse
    # committée, pour qu'un oubli soit visible plutôt que silencieux.
    out(f"\n=== TRACE À REPRENDRE DANS LE DÉPÔT : {answers.name} ===")
    out("(le VPS ne peut pas pousser — cette sortie EST la copie de "
        "référence ; health_check signale une question sans réponse "
        "committée)")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--context", required=True,
                    help="markdown file: context + numbered questions")
    ap.add_argument("--lens", choices=("expert", "comex", "research"),
                    default="expert",
                    help="expert = trading panel; comex = multi-AI comex "
                         "(all six seats, scores /5); research = "
                         "practitioner-knowledge survey (cite sources)")
    ap.add_argument("--vendors", default=None,
                    help="comma-separated voice filter (e.g. grok,gemini)")
    args = ap.parse_args(argv)
    prompt = {"comex": COMEX_PROMPT,
              "research": RESEARCH_PROMPT}.get(args.lens, CONSULT_PROMPT)
    title = {"comex": "Comex multi-IA",
             "research": "Recherche praticiens"}.get(args.lens, "Consultation")
    return run_consult(Path(args.context), dict(os.environ),
                       prompt=prompt, title=title, vendors=args.vendors)


if __name__ == "__main__":
    raise SystemExit(main())
