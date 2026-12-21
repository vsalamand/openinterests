"""LA DOUBLURE TELEGRAM — STRICTE, et rien de plausible.

Quatre verbes déclarés, et quatre seulement : envoyer un message, éditer
son clavier, éditer son texte, répondre à un appui. Tout le reste ÉCHOUE —
un verbe inventé, un jeton non déclaré, un chat non déclaré, un message
qu'elle n'a jamais envoyé.

POURQUOI STRICTE
-----------------
Une doublure permissive a déjà coûté deux campagnes testnet à ce dépôt :
elle rendait un succès muet là où le vrai service aurait refusé, et le
défaut n'apparaissait qu'en conditions réelles. Ici, aucune connexion : le
scellement réseau des scènes reste actif, et cette doublure ne l'ouvre pas.

PROVOQUER UNE PANNE SE DÉCLARE AUSSI
-------------------------------------
`pannes` associe un verbe à l'exception qu'il lèvera au prochain appel.
C'est un comportement DÉCLARÉ, pas une permissivité : sans lui, on ne
saurait pas éprouver ce qui arrive quand l'envoi réussit mais que la suite
échoue — exactement le cas qui laisse un message orphelin.
"""
from __future__ import annotations

import re

from openinterests.notify.telegram import TelegramError


class AppelNonDeclare(AssertionError):
    """Un appel que la doublure n'accepte pas — jamais une valeur rendue."""


class PanneTelegram(TelegramError):
    """Une panne de service, déclarée par la scène qui veut l'éprouver.

    C'est une `TelegramError` — la définition unique d'une panne du service,
    tenue par le module d'envoi — et non une exception quelconque : le
    répondeur ne nomme « affichage en retard » que les pannes du service.
    """


#: LES SEULES BALISES QUE L'API BOT REND, et celles-là seulement.
BALISES = ("b", "i", "u", "s", "code", "pre", "a", "blockquote",
           "blockquote expandable", "tg-spoiler")


def _balisage(verbe: str, texte: str, html) -> None:
    """Un texte HTML dont une balise n'existe pas chez Telegram, ou dont un
    chevron n'est pas échappé, part en erreur 400 : le message n'arrive
    pas. La doublure refuse là où le vrai service refuserait. Un texte nu
    n'est pas jugé — sans `parse_mode`, un chevron n'est qu'un caractère.
    """
    if not isinstance(html, bool):
        raise AppelNonDeclare(f"{verbe} : html n'est pas un booléen")
    if not html:
        return
    #: UNE BALISE ET SES SEULS ATTRIBUTS ADMIS : `href` sur un lien,
    #: `expandable` sur une citation. Sans eux, tout lien était refusé — plus
    #: strict que le vrai service, et aucune scène ne pouvait en envoyer un.
    ouvertes = re.findall(r'<(/?)([a-z0-9-]+)((?: [a-z-]+(?:="[^"<>]*")?)*)>', texte)
    for fermante, balise, attributs in ouvertes:
        nom = f"{balise}{attributs}" if balise == "blockquote" else balise
        if nom not in BALISES:
            raise AppelNonDeclare(f"{verbe} : balise <{nom}> inconnue de "
                                  f"l'API Bot")
        admis = {"a": r' href="https?://[^"<>]+"'}.get(balise, "")
        if attributs and balise != "blockquote" and (
                fermante or not re.fullmatch(admis, attributs)):
            raise AppelNonDeclare(f"{verbe} : attribut {attributs.strip()!r} "
                                  f"refusé sur <{balise}>")
    if texte.count("<") != len(ouvertes):
        raise AppelNonDeclare(f"{verbe} : chevron non échappé dans un texte "
                              f"HTML")


class TelegramDouble:
    """Un service Telegram de test, qui n'accepte QUE ce qu'on lui déclare.

    `jeton` et `chat` sont déclarés à la construction : un appel qui en
    porte d'autres échoue, au lieu de laisser passer une identité que le
    vrai service refuserait.
    """

    VERBES = ("send_message", "edit_message_reply_markup",
              "edit_message_text", "answer_callback_query", "send_photo")

    def __init__(self, *, jeton: str, chat: int, pannes: dict | None = None):
        if not isinstance(jeton, str) or not jeton:
            raise AppelNonDeclare("doublure construite sans jeton déclaré")
        if not isinstance(chat, int) or isinstance(chat, bool):
            raise AppelNonDeclare("doublure construite sans chat déclaré")
        for verbe in (pannes or {}):
            if verbe not in self.VERBES:
                raise AppelNonDeclare(f"panne déclarée sur un verbe inconnu : "
                                      f"{verbe!r}")
        self._jeton = jeton
        self._chat = chat
        self._pannes = dict(pannes or {})
        self._suivant = 1000
        self.envoyes: dict = {}
        self.appels: list = []

    def _verifie(self, verbe, jeton, chat=None) -> None:
        self.appels.append(verbe)
        if jeton != self._jeton:
            raise AppelNonDeclare(f"{verbe} : jeton non déclaré")
        if chat is not None and chat != self._chat:
            raise AppelNonDeclare(f"{verbe} : chat {chat!r} non déclaré")
        if verbe in self._pannes:
            raise PanneTelegram(f"{verbe} : {self._pannes.pop(verbe)}")

    def _connu(self, verbe, message_id) -> None:
        if message_id not in self.envoyes:
            #: ÉDITER UN MESSAGE QU'ELLE N'A PAS ENVOYÉ est exactement le
            #: cas qu'une doublure permissive laisserait passer.
            raise AppelNonDeclare(f"{verbe} : message {message_id!r} jamais "
                                  f"envoyé")

    def send_message(self, jeton, chat, texte, *, reply_markup=None,
                     silent=False, html=False) -> dict:
        self._verifie("send_message", jeton, chat)
        if not isinstance(texte, str) or not texte:
            raise AppelNonDeclare("send_message : envoi sans texte")
        if not isinstance(silent, bool):
            raise AppelNonDeclare("send_message : silent n'est pas un booléen")
        _balisage("send_message", texte, html)
        self._suivant += 1
        self.envoyes[self._suivant] = {"text": texte,
                                       "reply_markup": reply_markup,
                                       "silent": silent, "html": html}
        return {"message_id": self._suivant}

    def send_photo(self, jeton, chat, chemin, legende, *, reply_markup=None,
                   html=False, silent=False) -> dict:
        """Une photo et sa légende : le fichier doit exister, la légende tenir
        dans les 1 024 caractères de l'API — comme le vrai service."""
        from pathlib import Path
        self._verifie("send_photo", jeton, chat)
        if not Path(chemin).is_file():
            raise AppelNonDeclare(f"send_photo : fichier {chemin!r} absent")
        if not isinstance(legende, str) or not legende or len(legende) > 1024:
            raise AppelNonDeclare("send_photo : légende absente ou au-delà de 1 024 caractères")
        _balisage("send_photo", legende, html)
        self._suivant += 1
        self.envoyes[self._suivant] = {"text": legende, "reply_markup": reply_markup,
                                       "silent": silent, "html": html, "photo": str(chemin)}
        return {"message_id": self._suivant}

    def edit_message_reply_markup(self, jeton, chat, message_id, *,
                                  reply_markup=None) -> dict:
        self._verifie("edit_message_reply_markup", jeton, chat)
        self._connu("edit_message_reply_markup", message_id)
        self.envoyes[message_id]["reply_markup"] = reply_markup
        return {"message_id": message_id}

    def edit_message_text(self, jeton, chat, message_id, texte, *,
                          html=False, reply_markup=None) -> dict:
        self._verifie("edit_message_text", jeton, chat)
        self._connu("edit_message_text", message_id)
        if not isinstance(texte, str) or not texte:
            raise AppelNonDeclare("edit_message_text : édition sans texte")
        _balisage("edit_message_text", texte, html)
        if self.envoyes[message_id].get("photo") and len(texte) > 1024:
            #: LA LÉGENDE d'une photo, éditée par le transport réel quand l'API
            #: refuse d'en éditer le texte, tient dans 1 024 caractères.
            raise AppelNonDeclare("edit_message_text : légende au-delà de 1 024 caractères")
        self.envoyes[message_id]["text"] = texte
        self.envoyes[message_id]["html"] = html
        #: AS THE API: a text edit that names a keyboard sets it (the week's question, S5); one that names none keeps
        #: what this double always kept — the real API removes it, which no caller before S5 relied on
        if reply_markup is not None:
            self.envoyes[message_id]["reply_markup"] = reply_markup
        return {"message_id": message_id}

    def delete_message(self, jeton, chat, message_id) -> dict:
        self._verifie("delete_message", jeton, chat)
        self._connu("delete_message", message_id)
        self.envoyes.pop(message_id)
        return {"ok": True}

    def answer_callback_query(self, jeton, appui_id, texte, *,
                              alert=False) -> dict:
        self._verifie("answer_callback_query", jeton)
        if not isinstance(appui_id, str) or not appui_id:
            raise AppelNonDeclare("answer_callback_query : sans identifiant "
                                  "d'appui")
        return {"ok": True}

    def __getattr__(self, nom):
        #: TOUT LE RESTE ÉCHOUE — `deleteMessage`, `sendPhoto`, un verbe
        #: inventé : la doublure ne rend jamais un succès muet.
        raise AppelNonDeclare(f"appel non déclaré : {nom!r}")
