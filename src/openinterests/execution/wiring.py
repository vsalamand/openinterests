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
from .prelive import PreLiveGate

#: LES TROIS APPELS DU SDK QUI EXIGENT UN `Cloid`, et eux seuls. Le reste
#: de l'objet — `wallet`, `account_address`, `withdraw_from_bridge`,
#: `info`, `post` — est délégué sans transformation.
CONVERTED = ("order", "market_open", "cancel_by_cloid", "bulk_orders", "bulk_modify_orders_new")


def _cloid(valeur):
    """La chaîne du domaine devient l'objet que le SDK exige.

    `hyperliquid-python-sdk` type ses paramètres `cloid: Optional[Cloid]`
    et appelle `.to_raw()` PENDANT la sérialisation. La campagne
    `testnet-2026-09-11-02` est morte là : `'str' object has no attribute
    'to_raw'`, avant signature et avant envoi.

    L'IMPORT EST TARDIF, et il est ici et nulle part ailleurs : un
    signataire injecté sans SDK ne doit pas le faire charger. Ce qui n'est
    pas une chaîne passe tel quel — un `Cloid` déjà construit, ou `None`
    que le SDK admet.
    """
    if not isinstance(valeur, str):
        return valeur
    from hyperliquid.utils.types import Cloid
    return Cloid.from_str(valeur)


class _CloidSigner:
    """LE SIGNATAIRE, À LA DERNIÈRE FRONTIÈRE AVANT LA SÉRIALISATION.

    Il ne signe pas, ne construit rien, ne lit aucune clé : il enveloppe
    l'objet du SDK et convertit le `cloid` des appels qui l'exigent.
    Le domaine, le transcript et l'endpoint public `orderStatus` continuent
    de parler en chaîne hexadécimale — c'est leur identité, et elle ne
    change pas parce qu'une bibliothèque a un type.
    """

    def __init__(self, signataire):
        self._signataire = signataire

    def __getattr__(self, nom):
        """Tout ce qui n'est pas converti est l'objet lui-même."""
        return getattr(self._signataire, nom)

    def order(self, name, is_buy, sz, limit_px, order_type,
              reduce_only=False, cloid=None, builder=None):
        return self._signataire.order(
            name, is_buy, sz, limit_px, order_type,
            reduce_only=reduce_only, cloid=_cloid(cloid), builder=builder)

    def bulk_orders(self, order_requests, builder=None, grouping="na"):
        """THE GROUPED CALL OF A PREPARED ENTRY (Mainnet readiness plan, M3): a parent and its attached stop, each
        request's `cloid` converted like `order`'s, the grouping passed as given."""
        return self._signataire.bulk_orders(
            [{**r, "cloid": _cloid(r.get("cloid"))} for r in order_requests], builder, grouping)

    def market_open(self, name, is_buy, sz, px=None, slippage=None,
                    cloid=None, builder=None, reduce_only=False):
        """LE VERBE QUE LE SDK N'A PAS, TRADUIT SANS CHANGER DE SENS.

        `Exchange.market_open` n'accepte AUCUN `reduce_only` — l'appeler
        avec lève `TypeError`, avant signature et avant envoi, comme le
        `cloid` chaîne. Le transport gelé, lui, en passe un, et il a
        raison : *« les omettre ferait partir une fermeture comme une
        ouverture en sens inverse, qui double l'exposition au lieu de la
        solder »*.

        **Une fermeture n'appelle pas `market_close`.** Celui-ci RELIT la
        position et choisit lui-même le sens : ce serait une seconde
        lecture, et l'autorité du sens quitterait le noyau. Ce qui part est
        le message que `market_open` aurait produit — même coin, même sens,
        même quantité, même prix agressif, même `Ioc` — à la seule
        différence que le transport gelé exige déjà : `reduce_only=True`.

        LE PRIX AGRESSIF VIENT DU CALCUL DU SDK, pas d'une copie. Le
        recalculer ici ferait deux formules du même prix, et c'est la
        surface jumelle que ce dépôt paie en boucle.
        """
        signataire = self._signataire
        #: LE GLISSEMENT PAR DÉFAUT EST CELUI DU SDK, lu SUR LUI : un
        #: nombre recopié ici divergerait le jour où il change.
        if slippage is None:
            slippage = signataire.DEFAULT_SLIPPAGE
        if not reduce_only:
            return signataire.market_open(
                name, is_buy, sz, px, slippage, cloid=_cloid(cloid),
                builder=builder)
        agressif = signataire._slippage_price(name, is_buy, slippage, px)
        answer = signataire.order(
            name, is_buy, sz, agressif, {"limit": {"tif": "Ioc"}},
            reduce_only=True, cloid=_cloid(cloid), builder=builder)
        #: LA LIMITE ENVOYÉE, rendue au transport pour le journal (Mainnet readiness plan, M1 : la preuve de Close)
        return dict(answer, limit_px=agressif) if isinstance(answer, dict) else answer

    def cancel_by_cloid(self, name, cloid):
        return self._signataire.cancel_by_cloid(name, _cloid(cloid))

    def bulk_modify_orders_new(self, modify_requests):
        """MODIFY BY CLOID (manual trade mandate §0decies): the order it names and the one it keeps, both converted —
        the SDK calls `.to_raw()` on each."""
        return self._signataire.bulk_modify_orders_new(
            [{"oid": _cloid(m["oid"]), "order": {**m["order"], "cloid": _cloid(m["order"].get("cloid"))}}
             for m in modify_requests])


class _SignedTransport(HyperliquidTransport):
    """LE TRANSPORT GELÉ, PLUS UNE SEULE RESPONSABILITÉ.

    `hl_transport.py` est gelé octet pour octet, et trois des quatre appels
    signés du produit y vivent. Les quatre passent par `_signing()` : c'est
    donc `_signing()` qu'on spécialise, et rien d'autre.

    La méthode GELÉE garde tout ce qui compte : elle lit la clé, importe le
    SDK tardivement, construit le vrai `Exchange` et lève
    `TransportUnavailable` quand elle ne peut pas. Cette surcharge n'ajoute
    ni lecture de clé, ni construction, ni refus.
    """

    def _signing(self):
        """Rend l'enveloppe, et toujours la même.

        UN SIGNATAIRE INJECTÉ N'EST PAS ENVELOPPÉ. Les tests qui en passent
        un tournent sans le SDK, et l'envelopper le ferait charger. Le
        chemin de production, lui, n'injecte rien : il traverse donc
        obligatoirement l'adaptateur.

        IDEMPOTENT PAR LE CACHE DU TRANSPORT. Après le premier appel, le
        cache PORTE l'enveloppe : la branche d'injection la rend telle
        quelle. Aucun ordre d'appel ne compte, et aucun appelant n'a à
        remplacer quoi que ce soit.
        """
        if self._signer is not None:
            return super()._signing()
        self._signer = _CloidSigner(super()._signing())
        return self._signer


class Wiring:
    """Le point unique où le signataire, le compte et le réseau sont fixés.

    `network` est obligatoire et sans défaut, et le mainnet garde son
    consentement explicite : les deux gardes sont ceux du transport, et il
    n'y en a qu'un jeu.
    """

    def __init__(self, *, network, account_address=None, signer=None,
                 withdrawal=None, withdrawal_amount=None, http=None,
                 i_know_this_is_real=False, journal_path=None):
        self.transport = _SignedTransport(
            network, account_address=account_address, signer=signer,
            i_know_this_is_real=i_know_this_is_real, http=http)
        self.network = self.transport.network
        self.account = self.transport.account_address
        # UN MONTANT QUI N'EN EST PAS UN NE PART PAS, et il est refusé
        # ICI — avant qu'aucun adaptateur existe, donc avant tout appel.
        # Un booléen, un zéro, un négatif, un `NaN` ou une chaîne ne
        # dimensionnent aucun retrait.
        checked = None if withdrawal_amount is None \
            else read_quantity(withdrawal_amount)
        if withdrawal_amount is not None and checked is None:
            raise ExecutionRefusal(
                f"montant de retrait inexploitable ({withdrawal_amount!r}) — "
                "un retrait est un mouvement d'argent, et rien ne part sur "
                "une valeur qu'on ne sait pas lire")
        #: LE MONTANT RETENU EST CELUI QUI A ÉTÉ VÉRIFIÉ, et pas la valeur
        #: brute. La forme précédente jetait le résultat du contrôle et
        #: reconvertissait la valeur d'origine au moment de l'appel : deux
        #: chemins vers le même fait, un seul contrôlé. Aucune valeur
        #: admise aujourd'hui ne les fait diverger — `read_quantity` refuse
        #: tout ce qui n'est pas déjà un nombre —, et c'est précisément
        #: pourquoi il faut le fermer maintenant : la garantie reposait sur
        #: le détail interne d'une autre fonction, pas sur ce module.
        self.withdrawal_amount = checked
        #: L'ADAPTATEUR, CONSTRUIT UNE SEULE FOIS ET PUBLIC : c'est lui
        #: que la porte reçoit et lui que le pilote utilise.
        self.withdrawal = (withdrawal if withdrawal is not None
                           else self._withdrawal_adapter())
        self.gate = PreLiveGate(
            withdrawal=self.withdrawal,
            account=self.account, network=self.network,
            journal_path=journal_path)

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

    def agent_address(self):
        """L'ADRESSE DE L'AGENT, DÉRIVÉE DE LA FORME RÉELLE DU SIGNATAIRE.

        Le signataire du SDK est `hyperliquid.exchange.Exchange`. Établi
        hors réseau sur l'objet réel : il n'a **pas** d'attribut `address`
        — un `getattr(signataire, "address")` rend `None` — mais il porte
        `wallet`, le compte local, dont `address` EST celle de l'agent.

        `account_address` N'EST PAS cette adresse : c'est le compte maître
        POUR LEQUEL on signe. Les confondre ferait comparer le compte à
        lui-même, et le contrôle de rattachement passerait toujours — un
        garde qui ne garde rien.

        Rend `None` quand la forme n'est pas là. Une adresse absente ne se
        remplace pas par une valeur plausible : c'est à l'appelant de
        refuser, et il refuse nommément.
        """
        portefeuille = getattr(self._signing(), "wallet", None)
        adresse = getattr(portefeuille, "address", None)
        return adresse if isinstance(adresse, str) and adresse else None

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
                self.withdrawal_amount, self.account)

        return attempt
