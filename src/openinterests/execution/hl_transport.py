"""LE TRANSPORT HYPERLIQUID — et les trois issues qu'il ne confond jamais.

Il implémente le port que `execution.Executor` attend : `place`, `cancel`,
`order_status`, `snapshot`. Tout ce qui décide vit dans `execution.py` ; ici
on ne fait que parler au réseau et RANGER ce qu'on reçoit. C'est cette
séparation qui permet de prouver les pannes sans exchange et sans argent.

L'IDENTITÉ DU FAIT D'EXCHANGE EST L'`oid`, PAS LE `cloid`
----------------------------------------------------------
`MACHINE-V2.md` §2ter.3 : `openOrders` rend `coin, limitPx, oid, side, sz,
timestamp` et les lignes de `userFills` portent `oid` et `tid` — la
présence d'un `cloid` dans l'une ou l'autre n'est documentée NULLE PART.
Le rapprochement se fait donc par `oid` ; le `cloid` ne sert qu'à retrouver
un ordre par `orderStatus` quand l'accusé s'est perdu. Une ligne sans `oid`
exploitable est une réponse malformée, pas un ordre anonyme : elle rend la
lecture entière inutilisable.

TROIS ISSUES, ET UNE QUATRIÈME CHOSE QUI N'EN EST PAS UNE
----------------------------------------------------------
  - **accepté** : l'exchange a pris l'ordre ;
  - **refusé** : l'exchange dit lui-même qu'il n'en veut pas. Fait
    déterministe : le coin est libre, on peut réessayer plus tard ;
  - **inconnu** : pas de réponse, ou une réponse qu'on ne sait pas lire.
    Rien n'est établi — l'ordre a pu partir.

Et `TransportUnavailable` : on n'a PAS PU demander. Clé absente,
bibliothèque absente, réseau non déclaré, compte inconnu. Ce n'est aucune
des trois. La livraison précédente rangeait ce cas dans « refusé », et son
contrôle de retrait rapportait donc « retrait refusé » sans avoir jamais
appelé l'exchange — le contrôle le mieux noté aurait été celui qui n'appelle
rien.

UNE RÉPONSE ILLISIBLE N'EST PAS UN REFUS
-----------------------------------------
La distinction coûte de l'argent dans les deux sens. Un refus libère le
coin ; l'inconnu le bloque. Ranger l'illisible dans « refusé » revient à
déclarer plat ce dont on ne sait rien — l'unique erreur qui coûte.

ET « ILLISIBLE » VAUT LIGNE PAR LIGNE, PAS SEULEMENT POUR LA RÉPONSE ENTIÈRE
----------------------------------------------------------------------------
Une ligne qu'on ne sait pas lire — un ordre qui n'est pas un enregistrement,
une taille de position malformée, une exécution sans quantité lisible — rend
la LECTURE inutilisable. La filtrer ferait disparaître ce qu'elle décrit :
une position ouverte deviendrait une absence de position, et le noyau
lèverait sa protection. Une seule règle pour les trois listes, parce qu'une
règle tenue sur deux listes et pas sur la troisième est la forme de défaut
que ce projet paie en boucle.

LE RÉSEAU SE DÉCLARE, IL NE SE DEVINE JAMAIS
---------------------------------------------
`network` est obligatoire et sans défaut. Un défaut serait la valeur
utilisée le jour où quelqu'un oublie de la passer : si c'est le testnet, on
croit tester en production ; si c'est le mainnet, on envoie de l'argent réel
en croyant tester. Le mainnet exige en plus un consentement explicite — un
booléen n'empêche pas une bêtise volontaire, il empêche l'involontaire.

LA CLÉ N'EST JAMAIS RENDUE, JAMAIS JOURNALISÉE, JAMAIS AFFICHÉE
----------------------------------------------------------------
Elle entre par l'environnement, sert à signer, et rien de ce module ne peut
la faire ressortir : aucun attribut ne la porte, aucun message ne l'inclut,
et un filet de dernier recours masque sa valeur dans tout texte sortant —
pour la trace d'exception d'une bibliothèque tierce, qu'on ne contrôle pas.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Ni contrôle de retrait, ni vérification d'agent, ni sonde de contrat : ils
appartiennent à la porte pré-live, qui n'est pas dans cette livraison. Ni
mise à plat, ni coupe-circuit, ni surveillance : lot L2. Aucune requête de
ce module n'a jamais été envoyée à un vrai exchange sous le lot L1.
"""
from __future__ import annotations

import json
import math
import os
import time
import urllib.request

from .execution import (ACCEPTED, REJECTED, UNKNOWN, TransportUnavailable,
                        TAKE_PROFIT, is_a_stop, read_instant, read_oid,
                        read_quantity)

#: Les deux réseaux, nommés. Aucun défaut : voir l'en-tête.
ENDPOINTS = {
    "testnet": "https://api.hyperliquid-testnet.xyz",
    "mainnet": "https://api.hyperliquid.xyz",
}

#: La variable qui porte la clé de l'agent. Jamais écrite ailleurs, jamais
#: rendue par une fonction, jamais mise dans un message.
KEY_ENV = "HL_AGENT_KEY"
#: L'adresse du COMPTE (le maître), distincte de celle de l'agent.
ACCOUNT_ENV = "HL_ACCOUNT_ADDRESS"

#: Plafond de l'historique d'exécutions rendu par Hyperliquid. Un historique
#: QUI TOUCHE SON PLAFOND tronque en silence : il ne prouve alors l'absence
#: de rien, et le noyau doit le savoir. Le défaut jumeau — « funding absent
#: donc zéro » — a contaminé une campagne entière ; il ne se repaie pas.
FILLS_CAP = 2000

_SLIPPAGE = 0.01
#: THE BOUND A MARKET ORDER CARRIES (an IOC limit this far from the mid, the SDK's `market_open`), as the page says it
SLIPPAGE = _SLIPPAGE


def _redact(text: str) -> str:
    """Le filet de dernier recours. On ne compte pas dessus — on compte sur
    le fait de ne jamais mettre la clé dans un message — mais un filet qui
    ne sert jamais ne coûte rien, et celui-ci couvre ce qu'on n'écrit pas
    soi-même."""
    key = os.environ.get(KEY_ENV)
    if key and key in text:
        return text.replace(key, "[CLÉ MASQUÉE]")
    return text


#: Les deux verbes qui envoient, et la forme documentée de leur succès. Un
#: décodeur commun aux deux ferait passer le succès de l'un pour celui de
#: l'autre — et une liste vide pour les deux.
ORDER, CANCEL = "order", "cancel"
#: A CHANGE'S SIGNED LIFETIME: the send's own (approved orders, #1136)
MODIFY_WINDOW_MS = 30_000


def read_order_answer(response, *, verb: str = ORDER) -> dict:
    """Ranger une réponse d'ordre ou d'annulation dans l'une des trois issues.

    LE PREMIER POINT AVEUGLE QU'IL NE FAUT PAS REPERDRE : Hyperliquid répond
    `status: ok` au niveau de la REQUÊTE même quand l'ordre est refusé, le
    refus réel étant niché dans `response.data.statuses[i].error`. Tester le
    statut de surface fait revenir un ordre REJETÉ comme un succès.

    LE SECOND : **la forme positive n'est pas la même selon le verbe**, et
    un décodeur qui les confond accepte tout ce qui n'est ni une erreur ni
    une absurdité — une liste vide, un enregistrement creux, la forme de
    l'autre verbe. L'annulation écrivait alors un fait d'annulation CERTAIN
    à partir d'une réponse illisible. Chaque verbe exige donc ici sa forme
    documentée, une fois et une seule :

      - `order`  : `statuses[0]` ∈ {`resting {oid}`, `filled {oid, totalSz,
                   avgPx}`}, exactement l'une des deux, avec un `oid`
                   exploitable ;
      - `cancel` : `statuses[0] == "success"`, la chaîne documentée.

    Tout le reste vaut INCONNU. Un refus libère ; l'inconnu bloque : ranger
    l'illisible du côté qui libère est l'unique erreur qui coûte.

    Le refus niché, lui, se lit sous les deux verbes — un point aveugle
    dupliqué se corrige une fois, ou pas du tout.
    """
    if not isinstance(response, dict) or "status" not in response:
        return {"outcome": UNKNOWN,
                "why": _redact(f"réponse illisible : {type(response).__name__}")}
    if str(response.get("status")) != "ok":
        # §2ter.4.2 : le rejet positif d'un envoi a UNE forme, et une seule
        # — `statuses[i].error` sans `oid`. Une enveloppe qu'on ne
        # comprend pas n'est pas cette forme. La ranger dans « refusé »
        # LIBÈRE le coin et autorise une entrée nouvelle, sur un ordre qui
        # a très bien pu partir.
        return {"outcome": UNKNOWN,
                "why": _redact(f"enveloppe inattendue : {response!r}")[:300]}

    body = response.get("response")
    if not isinstance(body, dict):
        return {"outcome": UNKNOWN, "why": "corps de réponse illisible"}
    data = body.get("data")
    if not isinstance(data, dict):
        return {"outcome": UNKNOWN, "why": "données de réponse illisibles"}
    statuses = data.get("statuses")
    if not isinstance(statuses, list) or len(statuses) != 1:
        # Un verbe, un ordre, un statut. Zéro n'accuse rien ; deux ne disent
        # pas lequel des deux est le nôtre.
        return {"outcome": UNKNOWN,
                "why": _redact(f"statuts de réponse illisibles : "
                               f"{statuses!r}")[:300]}
    status = statuses[0]

    if isinstance(status, dict) and status.get("error"):
        # « SANS `oid` » : une erreur qui porte quand même une identité
        # d'exchange décrit un ordre qui a EXISTÉ. Ce n'est pas le « jamais
        # arrivé », et deviner lequel des deux faits compte serait choisir
        # au hasard.
        #
        # L'identité se cherche PARTOUT dans l'enregistrement — à sa racine
        # comme dans ses formes. La chercher à un endroit et pas à l'autre
        # laisse passer exactement le cas qu'on croyait fermé, et un refus,
        # lui, LIBÈRE le coin.
        if _names_an_order(status):
            return {"outcome": UNKNOWN,
                    "why": _redact(f"refus portant une identité "
                                   f"d'exchange : {status!r}")[:300]}
        return {"outcome": REJECTED,
                "why": _redact(str(status["error"]))[:300]}

    if verb == CANCEL:
        if status == "success":
            return {"outcome": ACCEPTED}
        return {"outcome": UNKNOWN,
                "why": _redact(f"annulation sans son succès documenté : "
                               f"{status!r}")[:300]}

    if not isinstance(status, dict):
        return {"outcome": UNKNOWN,
                "why": _redact(f"statut illisible : {status!r}")[:300]}
    resting = status.get("resting") if isinstance(status.get("resting"),
                                                  dict) else None
    filled = status.get("filled") if isinstance(status.get("filled"),
                                                dict) else None
    if (resting is None) == (filled is None):
        # Ni l'une ni l'autre, ou les deux : aucune forme documentée ne
        # décrit ça, et deviner laquelle compte serait choisir au hasard.
        return {"outcome": UNKNOWN,
                "why": _redact(f"accusé sans forme documentée : "
                               f"{status!r}")[:300]}

    shape = resting if resting is not None else filled
    # L'ACCUSÉ PORTE L'`oid`, et c'est LUI l'identité du fait d'exchange :
    # `openOrders` et `userFills` ne portent que celle-là (§2ter.3).
    oid = read_oid(shape.get("oid"))
    if oid is None:
        return {"outcome": UNKNOWN,
                "why": _redact(f"accusé sans `oid` exploitable : "
                               f"{shape.get('oid')!r}")[:300]}
    out = {"outcome": ACCEPTED, "oid": oid}
    if filled is not None:
        # `filled {oid, totalSz, avgPx}` est la forme documentée : un
        # `filled` sans quantité exploitable n'est pas cette forme. Absente
        # ou nulle, l'exécution devient invisible — position ouverte,
        # exposition affichée à zéro ; négative, elle INVERSE l'exposition.
        # PAR `_quantity`, COMME TOUTE AUTRE TAILLE DE CE FICHIER. La
        # version précédente convertissait par un `float()` brut : les deux
        # chemins ne divergeaient pas encore, et ils divergent le jour où
        # une protection est ajoutée à l'un des deux — ce que le refus des
        # booléens vient de faire. Une question, une fonction.
        try:
            out["filled_qty"] = _quantity(shape.get("totalSz"),
                                          "exécution à l'envoi")
        except _Unreadable as exc:
            return {"outcome": UNKNOWN, "why": _redact(str(exc))[:300]}
    return out


#: A POSITION'S STOP OR TAKE-PROFIT ACCEPTED, WAITING FOR ITS TRIGGER (signed-trials gate, S1, S7): no `oid` in it — it
#: is found again by its `cloid` in the open orders
WAITING = "waitingForTrigger"
#: A TAKE-PROFIT ATTACHED TO A LIMIT, ACCEPTED, WAITING FOR ITS ORDER'S FILL (signed-trials gate, S2; lot L3): no `oid`
WAITING_FILL = "waitingForFill"


def read_order_answers(response, n: int, *, verb: str = ORDER) -> "list | None":
    """EACH ORDER OF ONE SEND, CLASSIFIED ALONE (trading plan, lot L2): `n` outcomes in the send's order, each exactly
    as `read_order_answer` classifies a send of that one order — a protection `waitingForTrigger` accepted —, or None
    when the envelope itself is unreadable or does not hold `n` statuses: then nothing of it is known, never refused."""
    if not isinstance(response, dict) or str(response.get("status")) != "ok":
        return None
    body = response.get("response")
    statuses = (body.get("data") or {}).get("statuses") if isinstance(body, dict) and isinstance(body.get("data"), dict) \
        else None
    if not isinstance(statuses, list) or len(statuses) != n:
        return None
    return [{"outcome": ACCEPTED, "oid": None} if s in (WAITING, WAITING_FILL) and verb == ORDER else
            read_order_answer({"status": "ok", "response": {"type": verb, "data": {"statuses": [s]}}}, verb=verb)
            for s in statuses]


def _names_an_order(status: dict) -> bool:
    """Le statut porte-t-il une identité d'exchange exploitable, où qu'elle
    soit ? À la racine de l'enregistrement, ou dans l'une de ses formes."""
    if read_oid(status.get("oid")) is not None:
        return True
    return any(read_oid(body.get("oid")) is not None
               for body in status.values() if isinstance(body, dict))


def read_status_answer(response) -> dict:
    """Ranger une réponse `orderStatus`. Documentée, classe A :

        {"status": "order",
         "order": {"order": {…, "oid": 91490942}, "status": "filled",
                   "statusTimestamp": …}}

    ou `{"status": "unknownOid"}` pour un ordre absent.

    TOUT LE RESTE EST INCONNU, jamais un refus. Un refus libère le coin ;
    l'inconnu le bloque. Et l'on ne classe RIEN ici : la taxonomie des
    statuts vit dans le noyau, où elle est fermée et testable. Le transport
    rend la chaîne telle qu'elle est arrivée.
    """
    if not isinstance(response, dict):
        return {"outcome": UNKNOWN,
                "why": _redact(f"réponse illisible : "
                               f"{type(response).__name__}")}
    outer = response.get("status")
    if outer == "unknownOid":
        return {"outcome": ACCEPTED, "status": "unknownOid", "oid": None}
    if outer != "order":
        return {"outcome": UNKNOWN,
                "why": _redact(f"statut de réponse inattendu : {outer!r}")[:300]}

    body = response.get("order")
    if not isinstance(body, dict):
        return {"outcome": UNKNOWN, "why": "corps de réponse illisible"}
    status = body.get("status")
    if not isinstance(status, str):
        return {"outcome": UNKNOWN,
                "why": _redact(f"statut d'ordre illisible : {status!r}")[:300]}
    inner = body.get("order")
    oid = read_oid(inner.get("oid")) if isinstance(inner, dict) else None
    if oid is None:
        # Sans `oid`, la réponse ne rattache l'ordre à RIEN : ni aux ordres
        # ouverts, ni aux exécutions. Elle n'est donc pas exploitable.
        return {"outcome": UNKNOWN,
                "why": "réponse sans `oid` exploitable"}
    return {"outcome": ACCEPTED, "status": status, "oid": oid}


class HyperliquidTransport:
    """Le port d'exécution, contre Hyperliquid, réseau déclaré.

    Le signataire et le lecteur d'endpoints publics sont des PARAMÈTRES.
    Les injecter permet de prouver les trois issues sans clé, sans réseau
    et sans argent — et une machine soudée à un vrai exchange n'est testée
    que le jour où il est trop tard.
    """

    def __init__(self, network: str, *, account_address: "str | None" = None,
                 i_know_this_is_real: bool = False, signer=None, http=None):
        if network not in ENDPOINTS:
            raise TransportUnavailable(
                f"réseau {network!r} inconnu — il se DÉCLARE, il ne se "
                f"devine pas : {sorted(ENDPOINTS)}")
        if network == "mainnet" and not i_know_this_is_real:
            raise TransportUnavailable(
                "mainnet demandé sans `i_know_this_is_real=True`. Ce booléen "
                "n'empêche pas une bêtise volontaire ; il empêche "
                "l'involontaire, qui est celle qui arrive")
        self.network = network
        self.base = ENDPOINTS[network]
        self.account_address = (account_address
                                or os.environ.get(ACCOUNT_ENV) or "")
        self._signer = signer
        self._http = http

    # -- ce qui parle au réseau ----------------------------------------
    def _info(self, body: dict):
        if self._http is not None:
            return self._http(body)
        request = urllib.request.Request(
            self.base + "/info", data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=20) as answer:
            return json.load(answer)

    def _signing(self):
        """Le signataire, ou un aveu qu'on ne peut pas demander."""
        if self._signer is not None:
            return self._signer
        key = os.environ.get(KEY_ENV)
        if not key:
            raise TransportUnavailable(
                f"${KEY_ENV} absent — rien à signer, donc rien n'a été "
                "demandé à l'exchange. Ce n'est pas un refus")
        try:                                   # import tardif, à dessein
            from eth_account import Account
            from hyperliquid.exchange import Exchange as HLExchange
        except ImportError as exc:
            raise TransportUnavailable(
                "`hyperliquid-python-sdk` ou `eth-account` absent — rien "
                "n'a été demandé à l'exchange") from exc
        self._signer = HLExchange(Account.from_key(key), self.base,
                                  account_address=self.account_address or None)
        return self._signer

    def _account(self) -> str:
        if not self.account_address:
            raise TransportUnavailable(
                f"${ACCOUNT_ENV} absent — sans l'adresse du compte, il n'y a "
                "personne à interroger")
        return self.account_address

    # -- le port -------------------------------------------------------
    def place(self, order: dict) -> dict:
        """Envoie un ordre. `reduce_only`, le SENS et l'identifiant client
        vont au SDK — les omettre ferait partir une fermeture comme une
        ouverture en sens inverse, qui double l'exposition au lieu de la
        solder."""
        signer = self._signing()
        buys = order["side"] > 0
        #: UNE SORTIE AU MARCHÉ PART DE SON PRIX MÉDIAN DE RÉFÉRENCE, lu ici sur le réseau du transport AVANT l'envoi
        #: et donné au SDK, qui en tire sa limite à 1 % (Mainnet readiness plan, M1 : chaque envoi de fermeture
        #: nomme son prix médian et sa limite). ILLISIBLE, LA SORTIE PART QUAND MÊME, au prix médian que le SDK lit
        #: lui-même (Vincent, 2026-09-02 : un garde qui empêche de se mettre à plat est un piège) ; le journal dit
        #: alors `reference_mid: null` — non lu, jamais un prix supposé — à côté de la limite réellement envoyée.
        exits = order.get("reduce_only") and not is_a_stop(order) and order.get("kind") != TAKE_PROFIT
        mid = self._reference_mid(order["coin"]) if exits else None
        try:
            if is_a_stop(order):
                trigger = order["trigger_px"]
                answer = signer.order(
                    order["coin"], buys, order["qty"], trigger,
                    {"trigger": {"triggerPx": trigger, "isMarket": True,
                                 "tpsl": "sl"}},
                    reduce_only=True, cloid=order["cloid"])
            elif order.get("kind") == TAKE_PROFIT:
                # UNE VENTE À SON PRIX : limite `Gtc`, reduce-only, qui
                # repose dans le carnet jusqu'à son exécution ou son
                # annulation — jamais au marché.
                answer = signer.order(
                    order["coin"], buys, order["qty"], order["limit_px"],
                    {"limit": {"tif": "Gtc"}}, reduce_only=True,
                    cloid=order["cloid"])
            else:
                answer = signer.market_open(
                    order["coin"], buys, order["qty"], mid, _SLIPPAGE,
                    cloid=order["cloid"],
                    reduce_only=bool(order.get("reduce_only")))
        except Exception as exc:
            # L'exchange n'a pas répondu. Il peut avoir reçu l'ordre, l'avoir
            # accepté, et la réponse s'être perdue : rien n'est établi.
            #
            # ET AUCUNE EXCEPTION N'EST TRIÉE ICI, C'EST DÉLIBÉRÉ. Un appel
            # invalide de notre côté — un mot-clé disparu d'une version du
            # SDK — se distingue AVANT l'appel, dans `_signing()`, où il est
            # connu avec certitude. Après, il ne se distingue plus : la même
            # `TypeError` peut venir de la construction de la requête (rien
            # n'est parti) ou du décodage de la réponse (l'ordre est passé).
            # Trier par type d'exception à cet endroit rendrait « rien n'a
            # été demandé » sur un ordre peut-être vivant — le sens dangereux
            # de l'erreur. « Inconnu » est le seul verdict qu'on puisse tenir.
            return {"outcome": UNKNOWN,
                    "why": _redact(f"{type(exc).__name__}: {exc}")[:300]}
        out = read_order_answer(answer, verb=ORDER)
        if exits:
            out = dict(out, reference_mid=mid,
                       limit_px=answer.get("limit_px") if isinstance(answer, dict) else None)
        return out

    def _reference_mid(self, coin: str) -> "float | None":
        """Le prix médian du contrat (`allMids`, son DEX pour « xyz:… »), ou None s'il ne se lit pas."""
        body = {"type": "allMids", **({"dex": coin.split(":")[0]} if ":" in coin else {})}
        try:
            got = float(self._info(body)[coin])
        except Exception:                               # noqa: BLE001
            return None
        return got if math.isfinite(got) and got > 0 else None

    def cancel(self, cloid: str, coin: str) -> dict:
        """Annule un ordre. MÊME CLASSIFICATION QUE `place`, et c'est le
        cœur du contrat : un refus métier déterministe (« cet ordre n'a
        jamais existé ») et une coupure réseau d'issue inconnue ne sortent
        pas par le même signal. Les confondre bloque un coin sain, ou pire,
        en libère un qui ne l'est pas."""
        signer = self._signing()
        try:
            answer = signer.cancel_by_cloid(coin, cloid)
        except Exception as exc:
            return {"outcome": UNKNOWN,
                    "why": _redact(f"{type(exc).__name__}: {exc}")[:300]}
        return read_order_answer(answer, verb=CANCEL)

    def modify(self, requests: list) -> list:
        """MODIFY ORDERS ON THE BOOK, IN ONE `batchModify` (manual trade mandate §0decies; Testnet trial of
        2026-11-08): each order named by its cloid and keeping it; a stop sent back as the reducing trigger it is, the
        rest as a resting Gtc limit. One outcome per request, read as `place` reads an order — and the statuses must
        be exactly one per request, or none is read: two statuses do not say which is ours."""
        signer = self._signing()
        sdk = []
        for r in requests:
            buys = r["side"] > 0
            kind = ({"trigger": {"triggerPx": r["trigger_px"], "isMarket": True, "tpsl": "sl"}}
                    if r.get("trigger_px") is not None else {"limit": {"tif": "Gtc"}})
            sdk.append({"oid": r["cloid"], "order": {
                "coin": r["coin"], "is_buy": buys, "sz": r["qty"],
                "limit_px": r["trigger_px"] if r.get("trigger_px") is not None else r["limit_px"],
                "order_type": kind, "reduce_only": bool(r.get("reduce_only")), "cloid": r["cloid"]}})
        #: SIGNED WITH ITS EXPIRY (consolidated review of lot B; the send's 30 s, #1136): a change arriving after the
        #: book was read unchanged is refused by the exchange, never applied late
        expire = getattr(signer, "set_expires_after", None)
        if expire is not None:
            expire(int(time.time() * 1000) + MODIFY_WINDOW_MS)      # before the call: our own fault is never unknown
        try:
            answer = signer.bulk_modify_orders_new(sdk)
        except Exception as exc:
            # After the call, an exception no longer tells « nothing left » from « left, answer lost »: unknown.
            return [{"outcome": UNKNOWN, "why": _redact(f"{type(exc).__name__}: {exc}")[:300]} for _ in requests]
        finally:
            if expire is not None:
                expire(None)
        statuses = ((answer.get("response") or {}).get("data") or {}).get("statuses") \
            if isinstance(answer, dict) and isinstance(answer.get("response"), dict) else None
        if not isinstance(statuses, list) or len(statuses) != len(requests):
            if isinstance(answer, dict) and str(answer.get("status")) != "ok":
                one = read_order_answer(answer, verb=ORDER)
                return [dict(one) for _ in requests]
            return [{"outcome": UNKNOWN, "why": _redact(f"statuts de modification illisibles : {statuses!r}")[:300]}
                    for _ in requests]
        return [read_order_answer({**answer, "response": {**answer["response"],
                                                          "data": {**answer["response"]["data"],
                                                                   "statuses": [st]}}}, verb=ORDER)
                for st in statuses]

    def set_isolated_leverage(self, coin: str, leverage: int) -> dict:
        """Sets the contract to ISOLATED margin at this leverage (Vincent,
        2026-10-08: every new position is isolated, never cross).

        `updateLeverage` neither opens nor changes a position: it sets the
        mode and the leverage of the NEXT opening. The same classification as
        `place`: an exception is an unknown outcome — the read-back
        (`activeAssetData`) decides, never this answer alone.
        """
        signer = self._signing()
        try:
            answer = signer.update_leverage(int(leverage), coin, is_cross=False)
        except Exception as exc:
            return {"outcome": UNKNOWN,
                    "why": _redact(f"{type(exc).__name__}: {exc}")[:300]}
        if isinstance(answer, dict) and answer.get("status") == "ok":
            return {"outcome": ACCEPTED}
        if isinstance(answer, dict) and answer.get("status") == "err":
            return {"outcome": REJECTED,
                    "why": _redact(str(answer.get("response")))[:300]}
        return {"outcome": UNKNOWN, "why": "unexpected answer shape"}

    def order_status(self, cloid: str) -> dict:
        """`orderStatus(user, cloid)` — RETROUVER un ordre par l'identité de
        l'intention, quand l'accusé s'est perdu (§2ter.2.3).

        La requête accepte « soit l'`oid` u64, soit le `cloid` hex de 16
        octets » — documenté, classe A. C'est un endpoint PUBLIC : aucune
        clé, aucune signature. Seule l'adresse du compte est nécessaire, et
        son absence n'est aucune des trois issues.

        `unknownOid` est rendu TEL QUEL : c'est une réponse lisible de
        l'exchange, et le refus de la convertir en « jamais arrivé »
        appartient au noyau, pas ici.
        """
        user = self._account()
        try:
            answer = self._info({"type": "orderStatus", "user": user,
                                 "oid": cloid})
        except Exception as exc:
            return {"outcome": UNKNOWN,
                    "why": _redact(f"{type(exc).__name__}: {exc}")[:300]}
        return read_status_answer(answer)

    def snapshot(self) -> dict:
        """Une lecture de l'exchange : ordres ouverts, positions,
        historique d'exécutions.

        Les trois voyagent ENSEMBLE parce qu'elles se jugent ensemble : une
        lecture partielle laisserait conclure « cet ordre n'a jamais
        abouti » à partir d'une moitié de réponse.

        Une ligne d'ordre SANS identifiant exploitable remonte telle
        quelle, avec `cloid: None`. L'écarter ferait disparaître un ordre
        vivant, et le noyau conclurait à une position plate.
        """
        user = self._account()
        try:
            rows = self._info({"type": "openOrders", "user": user})
            state = self._info({"type": "clearinghouseState", "user": user})
            history = self._info({"type": "userFills", "user": user})
        except Exception as exc:
            return {"outcome": UNKNOWN,
                    "why": _redact(f"{type(exc).__name__}: {exc}")[:300]}

        for answer in (rows, state, history):
            if isinstance(answer, dict) and answer.get("error"):
                return {"outcome": REJECTED,
                        "why": _redact(str(answer["error"]))[:300]}
        if not isinstance(rows, list) or not isinstance(state, dict) \
                or not isinstance(history, list):
            return {"outcome": UNKNOWN, "why": "lecture de forme inattendue"}

        try:
            return {"outcome": ACCEPTED, "open": _open_rows(rows),
                    "positions": _positions(state), "fills": _fills(history)}
        except _Unreadable as exc:
            return {"outcome": UNKNOWN, "why": _redact(str(exc))[:300]}


class _Unreadable(Exception):
    """Une ligne de la réponse qu'on ne sait pas lire.

    Elle ne se filtre pas et ne se remplace pas par une valeur par défaut :
    elle rend la LECTURE ENTIÈRE inutilisable, donc l'issue inconnue. C'est
    le seul traitement qui ne transforme pas une ambiguïté d'exchange en
    absence — la manière la plus discrète de croire plat ce qui ne l'est
    pas.
    """


def _size(value) -> float:
    """Une quantité, ou un aveu.

    `NaN` et les infinis sont des flottants parfaitement légaux et des
    tailles parfaitement inutilisables : les laisser passer ferait
    dimensionner un ordre sur une valeur qui n'en est pas une.

    UN BOOLÉEN NON PLUS N'EST PAS UNE TAILLE. `float(True)` vaut `1.0` : un
    `szi`, un `sz` ou un `totalSz` booléen entrait donc dans le livre comme
    une position d'une unité — le jumeau exact de `coin=True`, sur l'autre
    moitié de la ligne.
    """
    if isinstance(value, bool):
        raise _Unreadable(f"taille booléenne : {value!r}")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise _Unreadable(f"taille illisible : {value!r}") from None
    if not math.isfinite(number):
        raise _Unreadable(f"taille hors domaine : {value!r}")
    return number


def _identity(row, what) -> int:
    """L'`oid` d'une ligne de lecture, ou un aveu.

    §2ter.3.1/3.2 : `openOrders` rend `coin, limitPx, oid, side, sz,
    timestamp` et les lignes de `userFills` portent `oid` et `tid` — c'est
    documenté, et c'est la SEULE clé de rapprochement. La présence d'un
    `cloid` dans ces réponses n'est documentée nulle part (classe D) : elle
    n'est jamais supposée, et jamais lue.

    Une ligne sans `oid` exploitable est une réponse malformée, pas un
    ordre anonyme : elle rend la lecture ENTIÈRE inutilisable (§2ter.3.4).
    """
    oid = read_oid(row.get("oid"))
    if oid is None:
        raise _Unreadable(f"{what} sans `oid` exploitable : "
                          f"{row.get('oid')!r}")
    return oid


def _instant(row, what) -> int:
    """L'horodatage d'exchange d'une exécution, ou un aveu.

    §2ter.3.3, révision R9 : la fenêtre des fills d'`oid` inconnu se juge
    sur ce `time`. Une date illisible n'est jamais historique par défaut —
    elle rend la lecture entière inutilisable, comme un `oid` illisible.
    """
    when = read_instant(row.get("time"))
    if when is None:
        raise _Unreadable(f"{what} sans horodatage exploitable : "
                          f"{row.get('time')!r}")
    return when


def _quantity(value, what) -> float:
    """La taille d'un ordre ouvert ou d'une exécution : la MÊME règle que
    `read_quantity` du noyau — un nombre fini et strictement positif.

    Le sens d'une exposition est porté par la position, jamais par la
    taille. Une exécution négative se soustrairait d'une exécution réelle
    et la rendrait invisible — « croire plat ce qui ne l'est pas », par
    l'arithmétique. Une exécution nulle ne dimensionne rien, et un ordre
    ouvert de taille nulle n'est pas ouvert. (Les positions, elles, sont
    SIGNÉES, et une taille lisible et nulle y est une vraie absence : voir
    `_size` et `_positions`.)
    """
    number = read_quantity(_size(value))
    if number is None:
        raise _Unreadable(f"{what} d'une taille qui n'en est pas une : "
                          f"{value!r}")
    return number


def _coin(row, what) -> str:
    """Le coin d'une ligne de lecture, ou un aveu.

    §2ter.3.4 nomme les deux causes dans la même phrase : « une ligne sans
    `oid` lisible (OU SANS COIN) rend la lecture entière inutilisable ». Une
    exposition qu'on ne sait pas situer ne se borne à rien, et la borner
    quand même déclarerait sûrs des coins dont on ne sait rien. La règle
    vit donc au même endroit que celle de l'`oid` : une garantie tenue à un
    endroit et pas à l'autre est la forme de défaut que ce projet paie en
    boucle.
    """
    coin = row.get("coin")
    if not isinstance(coin, str) or not coin:
        raise _Unreadable(f"{what} qu'on ne sait pas situer : {coin!r}")
    return coin


def _open_rows(rows: list) -> list:
    """Les ordres ouverts, rapprochés par leur `oid`. Une ligne qui n'est
    pas un enregistrement, ou dont l'`oid` n'est pas exploitable, ne remonte
    pas du tout : elle rend la lecture inutilisable, parce qu'on ne sait
    même pas ce qu'elle décrivait."""
    out = []
    for row in rows:
        if not isinstance(row, dict):
            raise _Unreadable(f"ligne d'ordre illisible : {type(row).__name__}")
        out.append({"oid": _identity(row, "ordre ouvert"),
                    "coin": _coin(row, "ordre ouvert"),
                    "qty": _quantity(row.get("sz"), "ordre ouvert")})
    return out


def _positions(state: dict) -> list:
    """Le NET SIGNÉ par coin, tel que l'exchange le donne.

    Un short rendu positif serait une exposition inversée, et la protection
    partirait du mauvais côté. Une taille ILLISIBLE n'est ni zéro ni « pas
    de position » : elle rend la lecture inutilisable. Seul un `szi`
    lisible ET nul est une vraie absence.
    """
    entries = state.get("assetPositions")
    if not isinstance(entries, list):
        # LE DÉFAUT JUMEAU DE « FUNDING ABSENT DONC ZÉRO ». Lire une réponse
        # incomplète comme « aucune position » ferait disparaître une
        # position ouverte, et le noyau lèverait sa protection sur elle.
        # Seule une LISTE, même vide, dit quelque chose.
        raise _Unreadable(f"positions illisibles : {entries!r}")
    out = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise _Unreadable("ligne de position illisible")
        position = entry.get("position")
        if not isinstance(position, dict):
            raise _Unreadable("position illisible")
        net = _size(position.get("szi"))
        if not net:
            continue                      # lisible et nulle : vraiment plate
        out.append({"coin": _coin(position, "position ouverte"),
                    "net": net})
    return out


def _fills(history: list) -> "list | None":
    """L'historique d'exécutions, ou `None` s'il ne prouve rien.

    `None` est réservé à UN seul cas : le plafond. À son plafond, la
    réponse est tronquée en silence, un ordre absent de cette liste peut
    très bien y être plus loin, et le noyau refuse alors de conclure
    « jamais abouti ». Une ligne illisible, elle, ne rend pas `None` : elle
    rend la lecture inutilisable, comme les deux listes voisines.
    """
    if len(history) >= FILLS_CAP:
        return None
    out = []
    for row in history:
        if not isinstance(row, dict):
            raise _Unreadable(
                f"ligne d'exécution illisible : {type(row).__name__}")
        out.append({"oid": _identity(row, "exécution"),
                    "coin": _coin(row, "exécution"),
                    "qty": _quantity(row.get("sz"), "exécution"),
                    "time": _instant(row, "exécution")})
    return out
