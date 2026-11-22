"""PROPOSER LE MESSAGE DANS UN ORDRE SÛR — envoyer, enregistrer, armer.

`MACHINE-V2.md` §2quinquies.8 point 3 *(iv)* ; brief
`docs/tranches/2026-09-16-proposer-dans-un-ordre-sur.md`.

L'ORDRE EST LA GARANTIE
------------------------
1. Le message part **sans clavier**. Rien n'est actionnable tant que le
   registre ne sait pas quel message affiche quoi.
2. La proposition durable enregistre le `message_id` **réellement rendu**
   par le service — c'est celui que §2quinquies.8 point 3 *(iv)* exige de
   retrouver pour accepter un clic.
3. Le clavier est posé **sur ce message-là**, par son identifiant, jamais
   par un second envoi.

Inverser ces gestes rendrait un message actionnable que le registre ne
connaît pas : un clic arriverait sans rien à quoi le comparer.

CE QU'IL NE FAIT PAS
---------------------
Il n'ouvre aucune connexion : le transport lui est FOURNI. Il ne lit
aucune horloge. Il ne répond à aucun clic — c'est la livraison suivante.
Et il ne réutilise pas `notify.telegram.send_message` : celui-ci DÉCOUPE
un texte trop long en plusieurs messages, ce qu'une fiche d'approbation ne
doit jamais subir. La borne, elle, reste lue là-bas par le rendu.

`VOID` EST UN ÉTAT DU MESSAGE, PAS UN ÉVÉNEMENT DU REGISTRE
------------------------------------------------------------
Les événements des registres forment un ensemble clos, et la règle d'arrêt
du lot interdit toute écriture hors des trois événements de décision.
Quand la proposition refuse ou échoue APRÈS l'envoi, le message existe
sans ligne durable : on l'édite au mieux pour dire qu'il ne vaut rien.
Cette édition n'écrit rien, et son propre échec ne change rien à ce que le
registre établit.
"""
from __future__ import annotations

import re

from ..execution import ExecutionRefusal
from .approval_click import APPROUVER, REFUSER, callback_data
from .rendering import _papier, recommandation_seule, texte_initial

#: Ce qu'affiche un message qu'aucune ligne durable ne relie à une
#: intention. En anglais, comme toute l'interface, et sans ambiguïté : il
#: n'a jamais été proposé, donc aucun clic ne peut en naître.
VOID = "void — never proposed"

#: Les deux boutons du premier écran. Le second écran et ses réponses
#: appartiennent à la livraison suivante.
#: THE FIRST SCREEN'S WORDS, the asset page's (arbitrage H, Vincent's grouped validation of 2026-11-02): the order is
#: reviewed here, placed at the second screen
BOUTONS = (("Review order", APPROUVER), ("Reject", REFUSER))


#: L'ENTRÉE CHOISIE AU TRADE (Builder cadrage 42, § 5 ; Vincent, 2026-11-01) : « Approve Market », « Define Entry »
#: qui ouvre la page sur Limit buy, son menu ouvert — une limite ne se choisit que sur le web —, puis « Reject ». Le
#: marqueur est celui que la proposition porte dans son objectif (`recommendations_telegram.CHOSEN_AT_THE_TRADE`).
CHOISIE_AU_TRADE = " · entry chosen at the trade"
_PAGE = re.compile(r" · page (\S+)$")


def _clavier(nonce: str, proposee=None) -> dict:
    """Le clavier du premier écran, désignant l'intention par son nonce.

    La forme de la donnée de rappel vient du validateur d'appui, importée :
    la recopier ici en ferait deux définitions, qui divergeraient le jour
    où l'une changerait. Une entrée choisie au trade, sa page nommée : Review
    Market et Define Entry, puis Reject sur sa propre ligne.
    """
    objectif = str((proposee or {}).get("objective", ""))
    page = _PAGE.search(objectif)
    if CHOISIE_AU_TRADE in objectif and page:
        return {"inline_keyboard": [
            [{"text": "Review Market", "callback_data": callback_data(APPROUVER, nonce)},
             {"text": "Define Entry", "url": page.group(1) + "#limit"}],
            [{"text": "Reject", "callback_data": callback_data(REFUSER, nonce)}]]}
    return {"inline_keyboard": [[{"text": libelle,
                                  "callback_data": callback_data(geste, nonce)}
                                 for libelle, geste in BOUTONS]]}


def _identifiant(rendu) -> int:
    """Le `message_id` rendu par le service, ou un refus.

    Un identifiant qu'on ne sait pas lire ne s'enregistre pas : la
    condition *(iv)* comparerait plus tard un clic à une valeur qui n'a
    jamais désigné un message.
    """
    message_id = rendu.get("message_id") if isinstance(rendu, dict) else None
    if isinstance(message_id, bool) or not isinstance(message_id, int) \
            or message_id <= 0:
        raise ExecutionRefusal(
            f"le service a rendu {message_id!r} comme identifiant de message "
            f"— on ne sait pas désigner ce qui a été affiché")
    return message_id


class Emetteur:
    """L'ordre sûr, avec un transport FOURNI et un écrivain existant.

    `transport` porte les quatre verbes déclarés ; `proposeur` est
    l'écrivain des propositions, utilisé tel quel — son argument
    `message_id` existe déjà, et rien de lui n'est modifié ici.
    """

    def __init__(self, transport, proposeur, *, jeton, chat):
        if transport is None:
            raise ExecutionRefusal(
                "émetteur sans transport — il n'ouvre aucune connexion")
        #: SANS ÉCRIVAIN, L'ÉMETTEUR NE FAIT QUE RÉARMER. Le service
        #: d'approbation repose des claviers à la reprise mais ne propose
        #: jamais : l'écrivain d'`intentions.jsonl` est le runner, unique.
        #: `proposer` refuse alors, nommément.
        if not isinstance(jeton, str) or not jeton:
            raise ExecutionRefusal("émetteur sans jeton déclaré")
        if isinstance(chat, bool) or not isinstance(chat, int):
            raise ExecutionRefusal("émetteur sans chat déclaré")
        self._transport = transport
        self._proposeur = proposeur
        self._jeton = jeton
        self._chat = chat

    def _void(self, message_id) -> None:
        """Marquer le message au mieux. Son échec ne masque jamais la
        cause réelle : l'appelant doit voir ce qui a vraiment échoué."""
        try:
            self._transport.edit_message_text(self._jeton, self._chat,
                                              message_id, VOID)
        except Exception:                            # noqa: BLE001
            pass

    def proposer(self, fiche, *, boundary, strategy_id) -> dict:
        """Les trois gestes, dans l'ordre. Rend la ligne `proposée` écrite.

        Le texte est composé — donc vérifié et BORNÉ par le rendu —
        avant le moindre envoi : une fiche qu'on ne sait pas montrer
        entièrement ne part pas en deux messages dont le second pourrait
        manquer.

        LA STRATÉGIE EST FOURNIE, PAS DEVINÉE. La lire dans l'écrivain
        demanderait d'atteindre son état privé ; la recopier en ferait deux
        exemplaires. Elle est donc passée ici, et CONFRONTÉE à celle que la
        ligne durable porte : un écart signifie que l'écran a montré autre
        chose que ce que le registre établit.
        """
        if self._proposeur is None:
            raise ExecutionRefusal(
                "émetteur sans écrivain — il réarme, il ne propose pas")
        if not isinstance(strategy_id, str) or not strategy_id:
            raise ExecutionRefusal(
                "stratégie absente — l'écran ne peut pas dire d'où vient "
                "cette intention")
        #: LA BORNE EST TENUE PAR LE RENDU, PAS ICI. `texte_initial`
        #: refuse lui-même un texte plus long qu'un message : un second
        #: appel ne refuserait rien de plus, et une campagne a montré que
        #: le retirer ne faisait tomber aucune scène — du code inerte qui
        #: se lisait comme une garantie. Quand un état plus long que
        #: l'écran initial existera, il portera sa propre vérification.
        apercu = {**fiche, "strategy_id": strategy_id}
        texte = texte_initial(apercu)

        #: ENVOI SANS CLAVIER — rien n'est actionnable avant l'enregistrement.
        rendu = self._transport.send_message(self._jeton, self._chat, texte,
                                             reply_markup=None,
                                             html=_papier(fiche))
        try:
            message_id = _identifiant(rendu)
        except ExecutionRefusal:
            #: Le message existe et on ne sait pas le désigner : il ne vaut
            #: rien, et aucune proposition ne le réclamera.
            raise

        try:
            proposee = self._proposeur.propose(fiche, boundary=boundary,
                                               message_id=message_id)
        except Exception:                            # noqa: BLE001
            #: REFUS OU PANNE APRÈS L'ENVOI : le seul cas où un message
            #: existe sans ligne durable. On le marque, puis l'erreur
            #: remonte INCHANGÉE.
            self._void(message_id)
            raise

        if proposee.get("strategy_id") != strategy_id:
            #: L'ÉCRAN A MONTRÉ UNE AUTRE STRATÉGIE que celle du registre.
            #: Le message ne vaut rien : il dirait un fait que la ligne
            #: durable ne porte pas.
            self._void(message_id)
            raise ExecutionRefusal(
                f"la ligne durable porte la stratégie "
                f"{proposee.get('strategy_id')!r}, l'écran a montré "
                f"{strategy_id!r} — le message ne vaut rien")

        self.armer(proposee)
        return proposee

    def armer(self, proposee) -> dict:
        """Poser le clavier sur le message que la proposition désigne.

        IDEMPOTENT : reposer le même clavier sur le même message n'envoie
        rien de neuf. C'est ce qui rend la reprise sûre — ce qui n'a pas de
        ligne durable n'est jamais rattrapé.

        Un échec ici laisse le message SANS clavier et la proposition
        valide : aucun bouton n'existe, donc aucun clic ne peut naître.
        """
        nonce = proposee.get("nonce") if isinstance(proposee, dict) else None
        if not isinstance(nonce, str) or not nonce:
            raise ExecutionRefusal(
                "proposition sans nonce — aucun bouton ne peut la désigner")
        message_id = proposee.get("message_id")
        if isinstance(message_id, bool) or not isinstance(message_id, int) \
                or message_id <= 0:
            raise ExecutionRefusal(
                f"proposition sans message_id exploitable ({message_id!r}) — "
                f"le clavier n'a pas de message où se poser")
        #: A RECOMMENDATION WITHOUT ANY ORDER POSSIBLE GETS NO BUTTON (Vincent,
        #: 2026-10-02, the HBAR card): « Approve trade » would make one wait
        #: for an order that cannot be sent.
        return self._transport.edit_message_reply_markup(
            self._jeton, self._chat, message_id,
            reply_markup=None if recommandation_seule(proposee) else _clavier(nonce, proposee))
