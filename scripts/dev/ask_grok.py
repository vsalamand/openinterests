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
    "Contexte produit : un brief crypto BTC intraday (Day Trade Brief) publie "
    "a 13:00 UTC un plan conditionnel : no-trade zone, trigger long et trigger "
    "short evalues sur les CLOTURES de bougie 4h (16:00, 20:00, 00:00 UTC), "
    "TP/SL/R:R fixes, et des cards de suivi automatiques qui mesurent le plan "
    "meme si personne ne trade. Le lecteur est un trader particulier francais, "
    "mobile-first, qui a deja recu le plan a 13:00 avec un chart TradingView. "
    "QUESTION : faut-il lui envoyer une ALERTE Telegram quand une cloture 4h "
    "casse un trigger et active le plan (ex a 20:04 UTC : '4h close sous "
    "62,877 - plan short actif - TP 62,229 - SL 63,100') ? Reponds en te "
    "placant comme un day trader experimente : 1) le use case reel (que fait "
    "le trader entre 13:00 et la cassure ?) ; 2) cette alerte est-elle "
    "ESSENTIELLE, utile ou du bruit pour l'UX ? sois tranchant ; 3) le format "
    "et timing ideal de l'alerte ; 4) les pieges (faux sentiment d'urgence, "
    "sur-notification, FOMO). 350 mots max, en francais, direct."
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
