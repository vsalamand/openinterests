#!/usr/bin/env python3
"""One-off product-research probe: ask Grok a product question from the VPS
(where the xAI key lives). Output goes to the job logs. Read-only, no action.

Usage (VPS): PYTHONPATH=src ./.venv/bin/python scripts/dev/ask_grok.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))

from openinterests.data.http import post_json

QUESTION = (
    "Contexte : OpenInterests, un systeme de briefs crypto automatises pour UN "
    "lecteur, trader particulier francais, mobile-first, sur Telegram (un bot "
    "par asset). PHASE ACTUELLE : APPRENTISSAGE et calibration — le lecteur "
    "n'execute pas encore les plans ; des 'cards' automatiques (hashees, "
    "resolues sur les bougies) mesurent chaque plan publie pour verifier si la "
    "selection a un edge (verdict a N=40 cards). L'objectif du lecteur : "
    "apprendre a mieux lire le marche et juger le systeme sur pieces. "
    "SURFACE UX ACTUELLE : Swing Brief lundi/jeudi 06:30 UTC + un Swing Check "
    "court a 0$ les autres jours ; Day Trade Brief 13:00 UTC en semaine ; "
    "chaque brief = bias conditionnel, ladder de niveaux, trade plan "
    "conditionnel (trigger sur cloture de bougie, TP/SL, R:R, grades A/B/C, "
    "zone no-trade), flow & structure, verdict 'Action: flat inside X-Y', un "
    "chart TradingView du plan (triggers/TP/SL traces), un bloc 'Live cards' "
    "(etat de chaque card ouverte), le track record en tete, et des "
    "notifications de fill/resolution (entry filled / TP hit +R / SL hit -R). "
    "Direction editoriale deja actee : passer a un format court 'une histoire, "
    "une decision'. QUESTION : place-toi comme trader experimente ET mentor. "
    "1) Evalue cette UX pour un lecteur en phase d'APPRENTISSAGE (pas "
    "d'execution) : qu'est-ce qui sert vraiment a apprendre, qu'est-ce qui "
    "est du bruit ? 2) Qu'est-ce qui MANQUE pour transformer la lecture "
    "quotidienne en progression reelle de trader ? 3) Tes 3-5 ameliorations "
    "UX prioritaires, concretes, ordonnees par impact. Pas de flatterie, "
    "400 mots max, en francais."
)


def main() -> int:
    body = {"model": os.environ.get("OI_XAI_MODEL", "grok-4"),
            "messages": [{"role": "user", "content": QUESTION}],
            "max_tokens": 2000}
    resp = post_json("https://api.x.ai/v1/chat/completions", body,
                     headers={"Authorization": "Bearer " + os.environ["XAI_API_KEY"]},
                     timeout=120)
    print(resp["choices"][0]["message"]["content"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
