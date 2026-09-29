"""LE TRANSPORT TELEGRAM RÉEL — les quatre verbes déclarés, et la lecture des appuis.

`MACHINE-V2.md` §2quinquies.8 point 2 : « en long polling `getUpdates`,
sans port ouvert ni webhook ». Autorisation du premier contact Telegram réel :
Vincent, 2026-09-18.

LE CONTRAT EST CELUI DE LA DOUBLURE STRICTE
--------------------------------------------
`tests/l4_telegram_double.py` déclare quatre verbes — envoyer un message,
éditer son clavier, éditer son texte, répondre à un appui — avec des
signatures exactes. Ce module porte les MÊMES signatures sur l'API Bot, et
rend le `result` du service tel quel : `emission._identifiant` y lit le
`message_id`, comme sur la doublure. Un cinquième verbe, `lire_appuis`,
n'existe que pour la boucle : la doublure ne le déclare pas, et le
répondeur ne l'appelle jamais.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne découpe aucun texte (une fiche ne part jamais en deux messages : la
borne est tenue par le rendu), n'ajoute aucun `parse_mode` (le rendu est du
texte nu, jamais du HTML), ne journalise rien et ne garde pas le jeton :
il lui est FOURNI à chaque appel, comme sur la doublure. L'envoi de
`notify.telegram` porte déjà la seule façon de POSTer sans jamais laisser
le jeton dans une erreur ; elle est importée, pas recopiée.
"""
from __future__ import annotations

from ....notify.telegram import API, TelegramError, _post

#: Le délai du long polling, en secondes — ce que Telegram tient ouvert
#: avant de rendre une liste vide. Le délai HTTP le dépasse d'une marge.
ATTENTE_S = 25
MARGE_S = 10

#: Les mises à jour demandées : les appuis, et les messages pour la SEULE
#: commande que le récepteur connaît, /scan (Momentum Breakout Swing,
#: mandat §2 : le dernier résultat daté, jamais un nouveau scan). Tout autre
#: message reste ignoré par le service.
ADMISES = ("callback_query", "message")


#: L'ÉDITION SANS EFFET, telle que l'API la nomme : le message porte déjà
#: exactement ce qu'on lui demande. Constaté au premier parcours réel
#: (2026-09-21) : `editMessageText` sans `reply_markup` retire déjà le
#: clavier, et l'édition du clavier qui suit est sans effet — l'API répond
#: 400 à un état pourtant atteint.
SANS_EFFET = "message is not modified"


def _resultat(reponse) -> dict:
    """Le `result` d'une réponse `ok`, ou une panne NOMMÉE.

    `_post` rend le corps JSON tel quel. Un corps sans `ok: true` est une
    réponse que l'API documente comme un échec ; le laisser passer ferait
    lire un `message_id` dans une description d'erreur.
    """
    if not isinstance(reponse, dict) or reponse.get("ok") is not True:
        desc = reponse.get("description", "") if isinstance(reponse, dict) else ""
        raise TelegramError(f"telegram answer not ok: {desc}")
    return reponse.get("result")


def _edition(poster, url, payload, message_id) -> dict:
    """Une édition, IDEMPOTENTE : l'état demandé déjà en place est un
    succès, pas une panne.

    Sans cela, l'écran final levait « affichage en retard » au nominal, et
    chaque reprise déclarait un écran final non rattrapé sur un message qui
    l'affichait déjà. Toute autre erreur reste une panne nommée.
    """
    try:
        return _resultat(poster(url, payload, timeout=25))
    except TelegramError as exc:
        if SANS_EFFET in str(exc):
            return {"message_id": message_id, "unchanged": True}
        raise


class TransportTelegram:
    """L'API Bot, par les quatre verbes de la doublure, plus la lecture.

    `poster` est le seam de POST — `notify.telegram._post` par défaut —,
    remplaçable par une scène sans réseau. Il n'ouvre rien à la
    construction.
    """

    def __init__(self, *, poster=_post):
        self._poster = poster

    def _appel(self, jeton, methode, payload, *, timeout=25):
        return _resultat(self._poster(self._url(jeton, methode), payload,
                                      timeout=timeout))

    # -- les quatre verbes déclarés -------------------------------------

    def send_message(self, jeton, chat, texte, *, reply_markup=None,
                     silent=False, html=False) -> dict:
        payload = {"chat_id": chat, "text": texte,
                   "disable_web_page_preview": True}
        if html:
            #: LE SEUL ENDROIT OÙ UN BALISAGE EXISTE : les messages du
            #: produit paper, composés par `paper/telegram_text.py`, qui
            #: échappe toute valeur interpolée. Une fiche canary part
            #: toujours en texte nu — ses chiffres sont le consentement.
            payload["parse_mode"] = "HTML"
        if silent:
            #: UNE LIGNE SILENCIEUSE (contrat MVP 1 : refus, expiration,
            #: invalidation) arrive sans son ni badge.
            payload["disable_notification"] = True
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        return self._appel(jeton, "sendMessage", payload)

    def _url(self, jeton, methode) -> str:
        if not isinstance(jeton, str) or not jeton:
            raise TelegramError("telegram call without a token")
        return f"{API}/bot{jeton}/{methode}"

    def edit_message_reply_markup(self, jeton, chat, message_id, *,
                                  reply_markup=None) -> dict:
        #: RETIRER UN CLAVIER se dit par un clavier vide, pas par l'absence
        #: du champ : sans `reply_markup`, l'API ne change rien.
        payload = {"chat_id": chat, "message_id": message_id,
                   "reply_markup": reply_markup if reply_markup is not None
                   else {"inline_keyboard": []}}
        return _edition(self._poster, self._url(jeton, "editMessageReplyMarkup"),
                        payload, message_id)

    def delete_message(self, jeton, chat, message_id) -> dict:
        """EFFACER, POUR NE PAS ENCOMBRER LE FIL (Vincent, 2026-09-24).

        L'API refuse d'effacer un message de plus de 48 h ; l'appelant
        traite ce refus comme n'importe quel envoi manqué et n'insiste pas.
        Rien de durable ne disparaît : la décision vit dans les registres.
        """
        return self._appel(jeton, "deleteMessage",
                           {"chat_id": chat, "message_id": message_id})

    def edit_message_text(self, jeton, chat, message_id, texte, *,
                          html=False) -> dict:
        payload = {"chat_id": chat, "message_id": message_id, "text": texte,
                   "disable_web_page_preview": True}
        if html:
            payload["parse_mode"] = "HTML"
        return _edition(self._poster, self._url(jeton, "editMessageText"),
                        payload, message_id)

    def answer_callback_query(self, jeton, appui_id, texte, *,
                              alert=False) -> dict:
        return self._appel(jeton, "answerCallbackQuery",
                           {"callback_query_id": appui_id, "text": texte,
                            "show_alert": bool(alert)})

    # -- la lecture, pour la boucle seulement ----------------------------

    def lire_appuis(self, jeton, *, offset=None, attente_s=ATTENTE_S) -> list:
        """Les mises à jour depuis `offset`, en long polling.

        Rend la liste brute de l'API — chaque élément porte `update_id` et,
        pour un appui, `callback_query`. Une réponse qui n'est pas une liste
        est une panne nommée, jamais une liste vide : « rien à lire » et
        « je n'ai pas su lire » sont deux faits.
        """
        payload = {"timeout": int(attente_s), "allowed_updates": list(ADMISES)}
        if offset is not None:
            payload["offset"] = offset
        resultat = self._appel(jeton, "getUpdates", payload,
                               timeout=attente_s + MARGE_S)
        if not isinstance(resultat, list):
            raise TelegramError("telegram getUpdates did not return a list")
        return resultat
