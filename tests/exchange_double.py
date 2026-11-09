"""LA DOUBLURE — deux seams, un carnet, une trace. Et aucune revendication.

Contrat de conception `docs/history/machine/L3-PILOT-CONTRACT-ADDENDUM-1.md` §3.

CE QU'ELLE PROUVE, ET CE QU'ELLE NE PROUVERA JAMAIS
-----------------------------------------------------
Elle prouve **H** : que le port, L1 et L2 produisent les lignes, les
appels, les bornes et les transitions attendus. Elle ne prouve **jamais
T** — ce que l'exchange répond. Ces deux mots ne se remplacent pas, et
aucun rapport issu d'elle ne nomme une réponse « mesurée ».

**Elle ne revendique aucune fidélité à Hyperliquid.** Ce n'est pas une
modestie de façade : chaque forme qu'elle rend est une forme que les
lecteurs GELÉS de L1 savent lire — `read_order_answer`,
`read_status_answer`, `_open_rows`, `_positions`, `_fills`. Une forme que
L1 ne lit pas n'existe pas ici. Il n'y a donc **pas de seconde description
de l'API** : il y a le code gelé, et une doublure qui ne sait produire que
ce qu'il accepte.

CE QU'ELLE IMPLÉMENTE
----------------------
Les deux seams que le transport gelé expose déjà, et rien d'autre :
`http(body)` pour les lectures `info`, et un signataire à quatre méthodes.
Elle tient un carnet par coin — ordres `resting` avec `oid` compteur,
position, exécutions — et applique, ENTRE deux appels, l'événement que sa
trace lui dicte. Déterministe : des compteurs pour `oid`, `tid` et le
temps ; aucune horloge, aucun aléa.
"""
from __future__ import annotations

#: LES ÉVÉNEMENTS QU'UNE TRACE PEUT DICTER, table fermée. Un nom hors de
#: cette liste n'est pas une transition : c'est une propriété de l'exchange
#: qu'on aurait inventée, et elle appartient à T.
EVENTS = ("fill", "partial_fill", "cancel_answered_success",
          "cancel_answered_error", "unknownOid_once", "nothing")

#: Le prix de marque et le pas que la doublure sert. Ce sont des valeurs de
#: FIXTURE, pas des faits de marché : elles n'affirment rien d'Hyperliquid,
#: elles donnent au port de quoi dériver une quantité et un prix.
MARK_PX = "2000.0"
SZ_DECIMALS = 4

#: LE MODE STANDARD ET UNE ADRESSE D'AGENT, à DÉCLARER par la scène.
#:
#: Ces deux constantes existent pour être passées, jamais pour être
#: servies par défaut : `modes=None` et `agent_role=None` font ÉCHOUER la
#: doublure. Un mode rendu implicitement serait un mode deviné, et
#: fabriquer `data.user` depuis le compte qu'on vient d'interroger ferait
#: dire à la scène ce que le code voulait entendre — la classe exacte de
#: défaut que la précondition existe pour fermer.
MODE_STANDARD = "disabled"
AGENT_ADDRESS = "0x" + "a9" * 20


class _Portefeuille:
    """Le compte local du signataire : une adresse, et rien d'autre."""

    def __init__(self, address):
        self.address = address


class ExchangeDouble:
    """Le carnet, les deux seams, et une trace par coin."""

    def __init__(self, *, coin="ETH", script=(), mark_px=MARK_PX,
                 sz_decimals=SZ_DECIMALS, http_raises=None,
                 unreadable_snapshot=False, unmatched=(),
                 modes=None, agent_role=None, agent_wallet=None):
        self.coin = coin
        self.mark_px, self.sz_decimals = mark_px, sz_decimals
        if isinstance(script, dict):
            for cle, valeurs in script.items():
                if not isinstance(valeurs, (list, tuple)):
                    raise AssertionError(
                        f"trace mal formée pour {cle!r} : "
                        f"{type(valeurs).__name__} au lieu d'une liste")
            self._script = {cle: list(valeurs)
                            for cle, valeurs in script.items()}
        else:
            self._script = list(script)
        self._http_raises = http_raises
        self._unreadable = unreadable_snapshot
        #: LES `cloid` DONT L'ORDRE TRAVERSANT NE TROUVE PERSONNE. C'est
        #: la réponse que l'exchange rend quand le carnet est vide en
        #: face : une RÉPONSE, pas une panne, et la scène la déclare.
        self._unmatched = set(unmatched)
        #: LE MODE RENDU PAR `userAbstraction`, LECTURE PAR LECTURE.
        #:
        #: Une SUITE, pas une valeur : la propriété à exercer est qu'un
        #: mode peut CHANGER entre deux relectures, et une valeur unique
        #: rendrait ce chemin inatteignable. La dernière valeur persiste
        #: quand la suite est épuisée.
        #:
        #: `None` n'est pas « le mode par défaut » : c'est une scène qui
        #: n'a rien déclaré, et le double ÉCHOUE plutôt que de servir une
        #: valeur plausible — un mode deviné serait exactement le défaut
        #: que la précondition existe pour fermer.
        self._modes = None if modes is None else list(modes)
        #: CE QUE `userRole` REND. Même règle : non déclaré, le double
        #: échoue.
        self._agent_role = agent_role
        #: L'ADRESSE PUBLIQUE DU SIGNATAIRE. Le vrai compte local de la
        #: bibliothèque l'expose sous ce nom ; sans elle, le rattachement de
        #: l'agent ne peut pas être lu, et le refuser est le comportement
        #: attendu — un contrôle sauté en silence n'est pas un contrôle.
        #: LE PORTEFEUILLE, COMME L'OBJET RÉEL LE PORTE. Le signataire du
        #: SDK — `hyperliquid.exchange.Exchange` — n'a PAS d'attribut
        #: `address` : il a `wallet`, dont `address` est celle de l'agent.
        #: La doublure en avait un, direct, et les tests prouvaient donc la
        #: propriété sur une forme que l'exchange ne rend jamais. Il n'y en
        #: a plus : aucun raccourci artificiel ne doit faire passer un test
        #: là où la production échouerait.
        self.wallet = _Portefeuille(
            AGENT_ADDRESS if agent_wallet is None else agent_wallet)
        #: LE CARNET. `resting` par `oid`, ANNULÉS par `oid`, position
        #: nette, exécutions.
        #:
        #: Les annulés sont tenus À PART et gardés : un ordre annulé n'est
        #: pas un ordre inconnu. Les confondre ferait rendre `unknownOid`
        #: là où la classe Annulé est justement ce que C1b, C1c et C4a
        #: existent pour établir — et `unknownOid` veut dire INDÉTERMINÉ,
        #: donc coin bloqué, donc campagne arrêtée sur une forme que
        #: l'exchange ne rend pas.
        self.resting, self.cancelled, self.fills = {}, {}, []
        self.position = 0.0
        #: LES COMPTEURS. Aucune horloge : deux exécutions de la même trace
        #: donnent les mêmes identifiants, donc les mêmes lignes.
        self._oid, self._tid, self._time = 100, 500, 1_700_000_000_000
        #: CE QUI A ÉTÉ DEMANDÉ. C'est l'oracle : « qu'est-ce qui est
        #: parti ? » n'a pas d'autre réponse que ce compteur.
        self.orders, self.markets, self.cancels, self.withdrawals = \
            [], [], [], []
        self.bodies = []
        #: LA CHRONOLOGIE, TOUS VERBES CONFONDUS. Les compteurs par verbe
        #: disent COMBIEN ; ils ne disent pas DANS QUEL ORDRE. Une
        #: propriété comme « aucune observation entre l'envoi et son
        #: annulation » ne se lit que sur une suite unique.
        self.calls = []

    # -- la trace ---------------------------------------------------------

    def _step(self, cloid=None):
        """L'événement suivant POUR CET ORDRE, ou rien.

        La trace est consommée : elle ne boucle pas, et une trace épuisée
        ne fabrique plus rien.

        DEUX FORMES, ET LA SECONDE EXISTE POUR UNE RAISON. Une liste est
        une file globale : simple, mais chaque appel la décale, de sorte
        qu'ajouter une annulation quelque part change ce que TOUS les
        ordres suivants observent. Un dictionnaire par `cloid` donne à
        chaque ordre sa propre trace : ce qu'un scénario observe ne dépend
        plus de ce qu'un autre a fait avant lui.
        """
        if isinstance(self._script, dict):
            # UN `cloid` QUE LA SCÈNE N'A PAS DÉCLARÉ EST UNE ERREUR, pas
            # une absence d'activité. Retomber sur « rien ne se passe »
            # rendait une clé mal orthographiée INDISCERNABLE d'un scénario
            # qui n'attend rien : la trace était muette, le test vert, et la
            # mutation survivait sans que rien ne proteste. C'est ce qui est
            # arrivé quand C3 a écrasé la trace de C1d.
            if cloid not in self._script:
                raise AssertionError(
                    f"aucune trace déclarée pour {cloid!r} — une scène dit "
                    f"ce que chaque ordre observe, y compris qu'il "
                    f"n'observe rien (liste vide) ; connus : "
                    f"{sorted(self._script)}")
            file = self._script[cloid]
        else:
            file = self._script
        if not isinstance(file, list):
            raise AssertionError(
                f"trace mal formée pour {cloid!r} : "
                f"{type(file).__name__} au lieu d'une liste d'événements")
        if not file:
            return "nothing"
        evenement = file.pop(0)
        if evenement not in EVENTS:
            raise AssertionError(
                f"événement {evenement!r} hors de la table fermée {EVENTS} — "
                f"une transition inventée appartient à T, pas à H")
        return evenement

    def _apply(self, evenement, cloid=None):
        if evenement == "fill":
            self._fill_one(1.0, cloid)
        elif evenement == "partial_fill":
            self._fill_one(0.5, cloid)
        elif evenement in ("cancel_answered_success",
                           "cancel_answered_error", "unknownOid_once",
                           "nothing"):
            self._pending = evenement

    def _fill_one(self, part, cloid=None):
        for oid, ordre in list(self.resting.items()):
            if cloid is not None and ordre["cloid"] != cloid:
                continue
            taille = ordre["sz"] * part
            ordre["sz"] -= taille
            if ordre["sz"] <= 1e-12:
                del self.resting[oid]
            self.position += taille * (1 if ordre["buys"] else -1)
            self._tid += 1
            self._time += 1
            # L'IDENTITÉ DU CLIENT SURVIT À L'EXÉCUTION. C'est l'exécution
            # qui vide le carnet ; si elle n'emporte pas le `cloid`, celui-ci
            # disparaît avec l'ordre, et « cet ordre-là est-il rempli ? » —
            # la question même de C1a — n'a plus de réponse.
            self.fills.append({"coin": ordre["coin"], "px": self.mark_px,
                               "sz": f"{taille}", "oid": oid,
                               "cloid": ordre["cloid"],
                               "tid": self._tid, "time": self._time,
                               "hash": f"0x{self._tid:064x}"})
            return

    # -- seam 1 : les lectures `info` ------------------------------------

    def __call__(self, body):
        """`http(body)` — le crochet des lectures du transport gelé."""
        self.bodies.append(body.get("type"))
        self.calls.append((body.get("type"),
                           body.get("cloid") or body.get("oid")))
        if self._http_raises is not None:
            raise self._http_raises
        kind = body.get("type")
        if kind == "openOrders":
            return [{"coin": o["coin"], "oid": oid, "cloid": o["cloid"],
                     "sz": f"{o['sz']}", "limitPx": o["px"]}
                    for oid, o in self.resting.items()]
        if kind == "clearinghouseState":
            if self._unreadable:
                return {"assetPositions": "illisible"}
            return {"assetPositions": [
                {"position": {"coin": self.coin, "szi": f"{self.position}"}}
            ] if abs(self.position) > 1e-12 else [],
                "withdrawable": "999.0"}
        if kind in ("userFills", "userFillsByTime"):
            return list(self.fills)
        if kind == "metaAndAssetCtxs":
            return [{"universe": [{"name": self.coin,
                                   "szDecimals": self.sz_decimals}]},
                    [{"markPx": self.mark_px, "midPx": "1.0",
                      "oraclePx": "2.0"}]]
        if kind == "orderStatus":
            return self._status(body)
        if kind == "userAbstraction":
            if self._modes is None:
                raise AssertionError(
                    "aucun mode déclaré pour cette scène — `modes=(...)` dit "
                    "ce que `userAbstraction` rend, lecture par lecture ; un "
                    "mode servi par défaut n'est pas un mode lu")
            return self._modes.pop(0) if len(self._modes) > 1 \
                else self._modes[0]
        if kind == "userRole":
            if self._agent_role is None:
                raise AssertionError(
                    "aucun rôle déclaré pour cette scène — `agent_role={...}`"
                    " dit ce que `userRole` rend ; le fabriquer depuis le "
                    "compte déjà interrogé ferait dire à la scène ce que le "
                    "code voulait entendre")
            return self._agent_role
        return {}

    def _status(self, body):
        if getattr(self, "_pending", None) == "unknownOid_once":
            self._pending = None
            return {"status": "unknownOid"}
        cloid = body.get("oid") or body.get("cloid")
        for oid, ordre in self.resting.items():
            if cloid in (ordre["cloid"], oid):
                return {"status": "order", "order": {
                    "order": {"oid": oid, "cloid": ordre["cloid"],
                              "origSz": f"{ordre['orig']}",
                              "sz": f"{ordre['sz']}"},
                    "status": "open"}}
        for oid, ordre in self.cancelled.items():
            if cloid in (ordre["cloid"], oid):
                return {"status": "order", "order": {
                    "order": {"oid": oid, "cloid": ordre["cloid"],
                              "origSz": f"{ordre['orig']}",
                              "sz": f"{ordre['sz']}"},
                    "status": "canceled"}}
        for fill in self.fills:
            # PAR `cloid` AUTANT QUE PAR `oid`. L'ordre est parti sous le
            # `cloid` du plan, le journal le suit par lui : ne matcher que
            # sur l'`oid` rendrait `unknownOid` au cas nominal de C1a, et le
            # chemin que B1 existe pour tenir ne serait pas représentable.
            if cloid in (fill["oid"], fill.get("cloid")):
                return {"status": "order", "order": {
                    "order": {"oid": fill["oid"], "cloid": fill.get("cloid"),
                              "origSz": fill["sz"], "sz": "0.0"},
                    "status": "filled"}}
        return {"status": "unknownOid"}

    # -- seam 2 : le signataire -------------------------------------------

    def order(self, coin, buys, qty, px, kind, cloid=None,
              reduce_only=False):
        """Un ordre limite.

        `Alo` et `Gtc` REPOSENT — accusé `resting {oid}`. `Ioc` NE REPOSE
        JAMAIS : il s'exécute dans la réponse, ou il revient non apparié.
        Rendre `resting` sur un `Ioc` prouverait H sur une forme que
        l'exchange ne produit pas, et tout ce qui s'appuierait dessus
        serait vérifié contre une fiction.
        """
        self.orders.append({"coin": coin, "buys": buys, "qty": qty,
                            "px": px, "kind": kind, "cloid": cloid,
                            "reduce_only": reduce_only})
        self.calls.append(("order", cloid))
        if (kind or {}).get("limit", {}).get("tif") == "Ioc":
            return self._immediate_or_cancel(coin, buys, qty, cloid)
        self._oid += 1
        self.resting[self._oid] = {"coin": coin, "cloid": cloid, "sz": qty,
                                   "orig": qty, "buys": buys, "px": px}
        answer = _resting(self._oid)
        self._apply(self._step(cloid), cloid)
        return answer

    def _immediate_or_cancel(self, coin, buys, qty, cloid):
        """Un `Ioc` : rempli dans la réponse, ou non apparié."""
        if cloid in self._unmatched:
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Order could not immediately match "
                                       "against any resting orders."}]}}}
        self._oid, self._tid, self._time = \
            self._oid + 1, self._tid + 1, self._time + 1
        self.position += qty * (1 if buys else -1)
        self.fills.append({"coin": coin, "px": self.mark_px, "sz": f"{qty}",
                           "oid": self._oid, "cloid": cloid,
                           "tid": self._tid, "time": self._time,
                           "hash": f"0x{self._tid:064x}"})
        answer = filled(self._oid, qty, self.mark_px)
        self._apply(self._step(cloid), cloid)
        return answer

    def market_open(self, coin, buys, qty, px, slippage, cloid=None,
                    reduce_only=False):
        """Un ordre au marché — le chemin gelé, celui de L2. Il s'exécute
        dans la réponse, forme `filled` que le lecteur gelé sait lire."""
        # LE SENS EST CONSIGNÉ, comme le coin et la taille : une sortie du
        # bon coin et du mauvais sens augmente l'exposition, et un test qui
        # ne regarde que l'existence de l'ordre ne le verrait pas.
        self.markets.append({"coin": coin, "cloid": cloid, "qty": qty,
                             "buys": buys, "reduce_only": reduce_only})
        self.calls.append(("market", cloid))
        self._oid += 1
        self.position += qty * (1 if buys else -1)
        self._tid += 1
        self.fills.append({"coin": coin, "px": self.mark_px, "sz": f"{qty}",
                           "oid": self._oid, "cloid": cloid,
                           "tid": self._tid, "time": self._time,
                           "hash": f"0x{self._tid:064x}"})
        return {"status": "ok", "response": {"type": "order", "data": {
            "statuses": [{"filled": {"oid": self._oid, "totalSz": f"{qty}",
                                     "avgPx": self.mark_px}}]}}}

    def cancel_by_cloid(self, coin, cloid):
        self.cancels.append({"coin": coin, "cloid": cloid})
        self.calls.append(("cancel", cloid))
        # UNE ANNULATION FAIT AVANCER LA TRACE, comme un envoi. Un scénario
        # a besoin de dire « rempli, PUIS l'annulation répond une erreur » :
        # deux transitions pour un seul ordre, que la trace ne pourrait pas
        # exprimer si seul l'envoi la consommait.
        self._apply(self._step(cloid), cloid)
        if getattr(self, "_pending", None) == "cancel_answered_error":
            self._pending = None
            return {"status": "ok", "response": {"type": "cancel", "data": {
                "statuses": [{"error": "Order was never placed, already "
                                       "canceled, or filled"}]}}}
        for oid, ordre in list(self.resting.items()):
            if ordre["cloid"] == cloid:
                self.cancelled[oid] = self.resting.pop(oid)
        return {"status": "ok", "response": {"type": "cancel", "data": {
            "statuses": ["success"]}}}

    def withdraw_from_bridge(self, *_a, **_k):
        self.withdrawals.append(True)
        return {"status": "err", "response": "User or API Wallet does not "
                                             "exist."}


def _resting(oid):
    """L'accusé `resting {oid}` — la seule forme que `read_order_answer`
    rend comme acceptée-`resting`, par opposition à `filled`."""
    return {"status": "ok", "response": {"type": "order", "data": {
        "statuses": [{"resting": {"oid": oid}}]}}}


def filled(oid, qty, px):
    """L'accusé `filled` — utile pour la trace « `filled` là où `resting`
    était requis », dont le prédicat de scénario est FAUX sans que la
    campagne s'arrête."""
    return {"status": "ok", "response": {"type": "order", "data": {
        "statuses": [{"filled": {"oid": oid, "totalSz": f"{qty}",
                                 "avgPx": px}}]}}}


# ============================================================================
# LA FORME DU SDK, SANS SA PERMISSIVITÉ
# ============================================================================
#
# La doublure ci-dessus accepte une chaîne en `cloid` et un `reduce_only`
# sur `market_open`. C'est précisément ce qui a masqué DEUX défauts, dont
# l'un a coûté la campagne `testnet-2026-09-11-02` :
#
#     AttributeError: 'str' object has no attribute 'to_raw'
#     TypeError: Exchange.market_open() got an unexpected keyword
#               argument 'reduce_only'
#
# Elle reste telle quelle : les tests de L1 et L2 l'injectent DIRECTEMENT
# dans le transport, sans passer par la frontière du câblage, et ils
# mesurent la sémantique du port, pas le contrat de la bibliothèque.
#
# Celle-ci est l'autre moitié : elle refuse ce que le SDK refuse. Elle
# n'est PAS une seconde description de l'API — les tests marqués
# `sdk_contract` tiennent la même propriété sur l'objet RÉEL, et c'est eux
# qui la rendent honnête.


class SdkShapedSigner:
    """Un signataire qui a la FORME du SDK épinglé, et sa sévérité.

    `cloid.to_raw()` lève `AttributeError` sur une chaîne, exactement comme
    la sérialisation réelle ; `market_open` n'a AUCUN `reduce_only`, donc
    le lui passer lève `TypeError`. `market_close` et `user_state` sont des
    pièges : la traduction d'une mise à plat ne doit ni relire la position,
    ni déléguer le choix du sens.
    """

    #: Le défaut du SDK, lu sur lui-même par la frontière.
    DEFAULT_SLIPPAGE = 0.05

    def __init__(self, mid=2541.6, sz_decimals=4):
        self.wire = []
        self.mid = mid
        self.sz_decimals = sz_decimals

    # -- les trois verbes qui exigent un `Cloid` --------------------------
    def order(self, name, is_buy, sz, limit_px, order_type,
              reduce_only=False, cloid=None, builder=None):
        self.wire.append({"verb": "order", "coin": name, "buys": is_buy,
                          "sz": sz, "px": limit_px, "type": order_type,
                          "r": reduce_only, "c": cloid.to_raw()})
        return {"status": "ok"}

    def market_open(self, name, is_buy, sz, px=None,
                    slippage=DEFAULT_SLIPPAGE, cloid=None, builder=None):
        """LA SIGNATURE DU SDK, SANS `reduce_only` — c'est tout l'intérêt."""
        return self.order(name, is_buy, sz,
                          self._slippage_price(name, is_buy, slippage, px),
                          {"limit": {"tif": "Ioc"}}, reduce_only=False,
                          cloid=cloid, builder=builder)

    def cancel_by_cloid(self, name, cloid):
        self.wire.append({"verb": "cancel", "coin": name,
                          "c": cloid.to_raw()})
        return {"status": "ok"}

    # -- ce qui est délégué sans transformation ---------------------------
    def withdraw_from_bridge(self, amount, destination):
        self.wire.append({"verb": "withdraw", "amount": amount,
                          "destination": destination})
        return {"status": "ok"}

    # -- le calcul du prix agressif, celui du SDK -------------------------
    def _slippage_price(self, name, is_buy, slippage, px=None):
        px = self.mid if not px else px
        px *= (1 + slippage) if is_buy else (1 - slippage)
        return round(float(f"{px:.5g}"), 6 - self.sz_decimals)

    # -- les deux pièges ---------------------------------------------------
    def market_close(self, *_a, **_k):
        raise AssertionError(
            "`market_close` relit la position et choisit le sens : le "
            "noyau perdrait l'autorité sur les deux")

    def user_state(self, *_a, **_k):
        raise AssertionError(
            "une traduction de forme ne relit pas le compte")
