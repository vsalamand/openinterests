"""LE CÂBLAGE — un signataire, un compte, un réseau, et deux consommateurs.

Lot **L3**. Il existe pour une raison unique : `MACHINE-V2.md` §2quater.6
gèle L1 et L2 **octet pour octet**, et la porte pré-live a besoin d'un
verbe que le transport ne porte pas. Ajouter ce verbe au transport
violerait le gel ; le réimplémenter ailleurs recréerait la surface jumelle
que ce projet paie en boucle.

Ce module tranche autrement : le signataire est construit **une seule
fois**, ici, et injecté au transport comme à la porte. Zéro octet de L1/L2
modifié, zéro duplication.

POURQUOI IL DEMANDE LE SIGNATAIRE AU TRANSPORT
------------------------------------------------
`HyperliquidTransport._signing()` est le SEUL endroit du dépôt qui
construit le signataire à partir de la clé — avec son import tardif du SDK
et son aveu « rien n'a été demandé à l'exchange » quand il manque. Le
recopier ici ferait deux endroits où la clé entre en mémoire, et deux
endroits à sécuriser. On l'appelle donc, malgré son underscore, et
tardivement : une absence de clé doit devenir « contrôle non exécuté » au
moment du contrôle, pas une exception à la construction.

UN RETRAIT EST UN MOUVEMENT D'ARGENT
-------------------------------------
L'adaptateur de retrait par défaut n'existe QUE si le montant est déclaré
explicitement. Sans lui, la porte rend « contrôle non exécuté » — jamais un
appel involontaire, jamais un « vert par absence ».
"""
from __future__ import annotations

from .execution import ExecutionRefusal, read_quantity
from .hl_transport import HyperliquidTransport
from .prelive import PERMISSION_SIGNATURES, PreLiveGate


class Wiring:
    """Le point unique où le signataire, le compte et le réseau sont fixés.

    `network` est obligatoire et sans défaut, et le mainnet garde son
    consentement explicite : les deux gardes sont ceux du transport, et il
    n'y en a qu'un jeu.
    """

    def __init__(self, *, network, account_address=None, signer=None,
                 withdrawal=None, withdrawal_amount=None, http=None,
                 i_know_this_is_real=False, journal_path=None,
                 permission_signatures=PERMISSION_SIGNATURES):
        self.transport = HyperliquidTransport(
            network, account_address=account_address, signer=signer,
            i_know_this_is_real=i_know_this_is_real, http=http)
        self.network = self.transport.network
        self.account = self.transport.account_address
        # UN MONTANT QUI N'EN EST PAS UN NE PART PAS, et il est refusé
        # ICI — avant qu'aucun adaptateur existe, donc avant tout appel.
        # Un booléen, un zéro, un négatif, un `NaN` ou une chaîne ne
        # dimensionnent aucun retrait.
        if withdrawal_amount is not None \
                and read_quantity(withdrawal_amount) is None:
            raise ExecutionRefusal(
                f"montant de retrait inexploitable ({withdrawal_amount!r}) — "
                "un retrait est un mouvement d'argent, et rien ne part sur "
                "une valeur qu'on ne sait pas lire")
        self.withdrawal_amount = withdrawal_amount
        self.gate = PreLiveGate(
            withdrawal=withdrawal if withdrawal is not None
            else self._withdrawal_adapter(),
            account=self.account, network=self.network,
            journal_path=journal_path,
            permission_signatures=permission_signatures)

    @property
    def signer(self):
        """Le signataire, par L'UNIQUE chemin qui y mène.

        La version précédente lisait le cache privé du transport — donc
        `None` tant que personne n'avait construit — pendant que
        l'adaptateur, lui, le construisait tard. Deux chemins vers le même
        fait, et un appelant pouvait lire « pas de signataire » alors qu'il
        en existait un.

        Un seul chemin désormais, et quand il ne peut pas aboutir il le DIT
        (`TransportUnavailable`) au lieu de rendre `None`.
        """
        return self._signing()

    def _signing(self):
        """Le signataire, construit une seule fois — par le transport, tard,
        et jamais ici."""
        return self.transport._signing()

    def _withdrawal_adapter(self):
        """LA DERNIÈRE FRONTIÈRE AVANT L'EXCHANGE, ou rien.

        Sans montant déclaré, il n'y a pas d'adaptateur : la porte rendra
        « contrôle non exécuté ». C'est délibéré — un retrait ne part pas
        parce qu'un objet a été construit.
        """
        if self.withdrawal_amount is None:
            return None

        def attempt():
            return self._signing().withdraw_from_bridge(
                float(self.withdrawal_amount), self.account)

        return attempt
