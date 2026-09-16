"""RÉPONDRE AUX APPUIS ET AFFICHER LA DÉCISION PUBLIÉE — rien de plus.

`MACHINE-V2.md` §2quinquies.8 point 3 ; brief
`docs/tranches/2026-09-16-repondre-aux-clics.md`.

L'ORDRE EST CELUI DE LA SPÉCIFICATION
--------------------------------------
« Alors seulement : ligne de décision durable, publication,
`answerCallbackQuery`, édition du message. Tout échec → réponse
explicative, aucune ligne. » Aucun écran n'annonce une décision que le
disque n'a pas encore rendue durable.

CHAQUE APPUI RELIT LES REGISTRES
---------------------------------
Aucune mémoire de processus ne remplace une lecture — à une exception
près, voulue : le premier appui « Approve » reste EN MÉMOIRE. Perdu au
redémarrage, il faut réappuyer, ce qui ne peut rien décider seul.

TOUT CE QUI PEUT REFUSER SE COMPOSE AVANT L'ÉCRITURE
-----------------------------------------------------
L'écran de confirmation et l'alerte sont composés avant tout effet. L'écran
final, lui, porte l'empreinte de la décision ÉCRITE : il vient après, et il
n'a ni champ facultatif ni longueur approchant la borne.

UN AFFICHAGE EN RETARD N'EST PAS UNE DÉCISION MANQUÉE
------------------------------------------------------
Si la réponse ou l'édition échoue APRÈS la publication, la décision reste
durable. Le répondeur le DIT — il ne lève pas, ce qui ferait croire à un
échec de décision — et la reprise rattrape l'affichage.

CE QU'IL NE FAIT PAS
---------------------
Il n'ouvre aucune connexion, ne lit aucune horloge, n'écrit qu'à travers
`Decideur`, et n'affiche jamais un mot d'ordre envoyé ou exécuté.
"""
from __future__ import annotations

from ....notify.telegram import TelegramError
from ..execution import ExecutionRefusal
from . import registry
from .approval_click import (CONFIRMATION_DEMANDEE, CONFIRMER,
                             DECISION_APPROUVEE, REFUSE, REFUSER,
                             callback_data, juger_appui)
from .deciding import DECIDEES
from .lifecycle import PROPOSEE, VIVANTE, fin_locale
from .publication import publication_concordante
from .rendering import (texte_alerte, texte_confirmation, texte_etat,
                        texte_initial)

#: CE QU'UNE REPRISE NOMME AU LIEU DE LEVER : une panne du service — dont
#: `TelegramError` est la définition unique, tenue par le module d'envoi —
#: ou une proposition qu'on ne sait plus montrer. Tout le reste est une
#: erreur de programmation, et remonte (constat du gate QA, #495).
RATTRAPABLES = (TelegramError, ExecutionRefusal)

#: Les deux boutons du second écran. `Reject` y reste : sans lui, une
#: demande de confirmation deviendrait un entonnoir.
BOUTONS_CONFIRMATION = (("Confirm", CONFIRMER), ("Reject", REFUSER))


def _clavier_confirmation(nonce: str) -> dict:
    return {"inline_keyboard": [[{"text": libelle,
                                  "callback_data": callback_data(geste, nonce)}
                                 for libelle, geste in BOUTONS_CONFIRMATION]]}


class Repondeur:
    """L'appui, du jugement à l'affichage — avec des pièces existantes.

    `transport` porte les quatre verbes déclarés ; `decideur` écrit et
    publie ; `emetteur` repose les claviers. Rien de leur procédure n'est
    recopié ici.
    """

    def __init__(self, transport, decideur, emetteur, *, jeton, chat, admis,
                 intentions_path, now):
        if transport is None or decideur is None or emetteur is None:
            raise ExecutionRefusal(
                "répondeur sans transport, décideur ou émetteur — il n'ouvre "
                "aucune connexion et n'écrit pas lui-même")
        self._transport = transport
        self._decideur = decideur
        self._emetteur = emetteur
        self._jeton = jeton
        self._chat = chat
        self._admis = admis
        self._intentions = intentions_path
        self._now = now
        #: LE SEUL ÉTAT EN MÉMOIRE : les premiers appuis `(nonce, identité)`.
        self._premiers = set()

    def _lire(self) -> tuple:
        return (registry.read(self._intentions),
                registry.read(self._decideur.path))

    def _afficher(self, message_id, texte) -> None:
        """L'écran final : texte, puis clavier retiré."""
        self._transport.edit_message_text(self._jeton, self._chat,
                                          message_id, texte)
        self._transport.edit_message_reply_markup(
            self._jeton, self._chat, message_id, reply_markup=None)

    def repondre(self, appui) -> dict:
        """Le verdict de l'appui, et l'effet qu'il autorise — rien d'autre."""
        appui_id = appui.get("id") if isinstance(appui, dict) else None
        if not isinstance(appui_id, str) or not appui_id:
            raise ExecutionRefusal(
                "appui sans identifiant — on ne sait pas à qui répondre")
        intentions, decisions = self._lire()
        verdict = juger_appui(appui, admis=self._admis, intentions=intentions,
                              decisions=decisions, maintenant=self._now(),
                              premiers_appuis=frozenset(self._premiers))

        #: REFUS : une réponse explicative, aucune ligne, aucune édition.
        if verdict["verdict"] == REFUSE:
            self._transport.answer_callback_query(self._jeton, appui_id,
                                                  verdict["reponse"])
            return verdict

        proposition, nonce = verdict["proposition"], verdict["nonce"]
        message_id = proposition["message_id"]
        auteur = appui["from"]["id"]

        #: PREMIER APPUI : aucune ligne. L'écran vient de la proposition
        #: RELUE, jamais du message affiché.
        if verdict["verdict"] == CONFIRMATION_DEMANDEE:
            ecran = texte_confirmation(proposition)
            self._premiers.add((nonce, auteur))
            self._transport.answer_callback_query(self._jeton, appui_id,
                                                  verdict["reponse"])
            self._transport.edit_message_text(self._jeton, self._chat,
                                              message_id, ecran)
            self._transport.edit_message_reply_markup(
                self._jeton, self._chat, message_id,
                reply_markup=_clavier_confirmation(nonce))
            return verdict

        #: DÉCISION : l'alerte se compose AVANT l'écriture ; l'écriture et la
        #: publication lèvent si elles échouent, et rien ne s'affiche alors.
        alerte = (texte_alerte(proposition)
                  if verdict["verdict"] == DECISION_APPROUVEE else None)
        resultat = self._decideur.enregistrer(verdict)
        self._premiers.discard((nonce, auteur))
        ecran = texte_etat(resultat["decision"], resultat["publication"])
        retard = None
        try:
            self._transport.answer_callback_query(
                self._jeton, appui_id, alerte or verdict["reponse"],
                alert=alerte is not None)
            self._afficher(message_id, ecran)
        except TelegramError as exc:
            #: LA DÉCISION EST DURABLE ET PUBLIÉE : seul l'affichage manque.
            #: Seule une PANNE DU SERVICE porte ce nom — une erreur de
            #: programmation remonte, car aucune reprise ne la corrigerait
            #: (constat du gate QA, #495).
            retard = f"affichage en retard ({exc}) — la reprise le rattrape"
        return {**verdict, **resultat, "affichage": retard}

    def reprendre(self) -> dict:
        """Après un redémarrage : publier ce qui manque, puis rattraper les
        écrans. Aucun appui n'est rejoué.

        Une proposition vivante retrouve son écran INITIAL et son clavier :
        les premiers appuis en mémoire sont perdus, et un message resté sur
        l'écran de confirmation n'offrirait plus aucun bouton utilisable.

        CHAQUE ÉCHEC EST NOMMÉ dans `échecs`, avec l'intention et la raison.
        Sans cela, une reprise qui ne rattrape rien parce que le service est
        tombé rendait exactement ce que rend une reprise sans rien à faire —
        un agrégateur muet, constaté par le gate QA (#495).
        """
        compte = self._decideur.reprendre()
        intentions, decisions = self._lire()
        for nom, etat in (("intentions", intentions), ("decisions", decisions)):
            if etat.get("verdict") != registry.INTACT:
                raise ExecutionRefusal(
                    f"registre des {nom} {etat.get('verdict')} — rien n'est "
                    f"rattrapé sur une chaîne qu'on ne sait pas suivre")
        propositions = {l.get("intention_id"): l for l in intentions["lines"]
                        if l.get("event") == PROPOSEE}
        affichees, rearmees, echecs, decidees = [], [], [], set()
        for ligne in decisions["lines"]:
            if ligne.get("event") not in DECIDEES:
                continue
            decidees.add(ligne.get("intention_id"))
            publication = publication_concordante(decisions["lines"], ligne)
            proposition = propositions.get(ligne.get("intention_id"))
            if publication is None or proposition is None:
                continue
            try:
                self._afficher(proposition["message_id"],
                               texte_etat(ligne, publication))
                affichees.append(ligne["intention_id"])
            except RATTRAPABLES as exc:
                echecs.append({"intention_id": ligne["intention_id"],
                               "raison": f"écran final non rattrapé ({exc})"})
        for ident, proposition in propositions.items():
            if ident in decidees or fin_locale(intentions, ident)["fin"] != VIVANTE:
                continue
            try:
                self._transport.edit_message_text(
                    self._jeton, self._chat, proposition["message_id"],
                    texte_initial(proposition))
                self._emetteur.armer(proposition)
                rearmees.append(ident)
            except RATTRAPABLES as exc:
                echecs.append({"intention_id": ident,
                               "raison": f"écran initial non rendu ({exc})"})
        return {**compte, "affichées": affichees, "réarmées": rearmees,
                "échecs": echecs}
