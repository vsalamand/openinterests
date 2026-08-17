#!/usr/bin/env python3
"""Envoie sur Telegram (bot AGENT) le texte reçu sur STDIN.

    ssh <vps> "cd ~/openinterests && PYTHONPATH=src ./.venv/bin/python \\
        analysis/send_notify.py" < message.txt

LE CANAL DE LIVRAISON DE LA REVUE HEBDOMADAIRE (2026-08-17, Vincent :
« où est-ce que je les reçois ? », après trois tirs de la Routine qui
collectaient des données puis s'arrêtaient — rien n'atteignait jamais
son téléphone). Une session Claude fraîche n'a pas les jetons Telegram
(ils ne vivent que dans le `.env` du VPS), donc elle ne peut jamais
parler à Telegram directement — elle passe par ce script, appelé par
`.github/workflows/notify.yml` avec le contenu de `deploy/.notify` sur
STDIN, jamais interpolé dans une commande shell (ce qui rouvrirait
toute la classe d'échappement/injection qu'un passage par variable
d'environnement ou par `-c` imbriqué a déjà coûté ailleurs dans ce
projet).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.notify import telegram  # noqa: E402


def is_blank(text: str) -> bool:
    """Vide, ou uniquement des lignes de commentaire `#` — le placeholder
    neutre laissé dans `deploy/.notify` entre deux usages ne doit jamais
    déclencher un envoi."""
    return all(not ln.strip() or ln.strip().startswith("#")
               for ln in text.splitlines())


def main(argv=None) -> int:
    text = sys.stdin.read()
    if is_blank(text):
        print("message vide ou uniquement des commentaires — rien à envoyer")
        return 0
    tok = os.environ.get("OI_TG_TOKEN_AGENT")
    chat = os.environ.get("OI_TG_CHAT_AGENT") or os.environ.get("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        print("!! pas de jeton/chat AGENT dans .env — notification NON envoyée")
        return 1
    try:
        telegram.send_message(tok, chat, text)
    except telegram.TelegramError as e:
        print(f"!! notification Telegram NON envoyée: {e}")
        return 1
    print("notification Telegram envoyée (bot AGENT)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
