"""LE PORT DU PILOTE — il témoigne, et il sait poser un ordre `resting`.

Contrat de conception `docs/history/machine/L3-PILOT-CONTRACT.md` §2, §5 ; contrat
de preuve L3 §3.2, §4.4, §5.2, §6.2.

POURQUOI IL EXISTE
-------------------
La pile gelée ne peut pas exprimer les chemins de repos de classe C :
`HyperliquidTransport.place` n'envoie qu'un ordre au marché ou un stop
déclencheur, et *C1-repos*, *C1-repos-sans-accusé*, *C4-repos* et la sonde
de mise à plat (§2ter.5, R7) exigent un ordre **`resting`** — et le chemin
de remplissage un ordre limite **traversant**. Trois issues étaient
possibles ; deux tombent.

Signer hors de L1 rendrait l'ordre invisible au journal, donc à
l'inventaire de la mise à plat, donc aux faits de §6.4 : « aucune position
ne survit à un arrêt » deviendrait faux pour un ordre en carnet. Ajouter un
verbe au transport gelé violerait « L1 et L2 inchangés, octet pour octet ».

Reste la troisième : **l'exécution passe par L1**, dont le port injecté est
celui-ci. Zéro octet gelé modifié, un seul journal, et la mise à plat reste
celle de `safety.py`.

LE TÉMOIN A UNE SEULE INSTANCE ET DEUX CROCHETS
------------------------------------------------
Les verbes SIGNÉS (`place`, `cancel`) sont témoignés ici, au port. Les
LECTURES `info` le sont au crochet `http`, où le verbe se lit dans
`body["type"]`. **Un appel ne traverse jamais les deux** : chaque fait
d'exchange est écrit par exactement un, sinon le transcript porterait deux
lignes pour une seule chose et la chaîne compterait double.

L'ACCUSÉ PERDU SE PRODUIT ICI, SANS MENTIR AU TRANSCRIPT
---------------------------------------------------------
Pour une intention dont la règle d'accusé est `discarded`, le port
enregistre la VRAIE réponse — `answer` avec son `oid` —, écrit
`discard(call_seq)`, et rend à l'`Executor` une issue `UNKNOWN`. Le journal
L1 écrit alors `undetermined` sans `ack`. C'est mot pour mot l'accusé
perdu de *C1-repos-sans-accusé* (addendum 1.7 §4.2) : perdu POUR
L'EXÉCUTEUR, et le transcript sait ce que l'exchange a répondu.
"""
from __future__ import annotations

import math
from types import MappingProxyType

from . import probe as R
from .execution import (ACCEPTED, UNDETERMINED, UNKNOWN,
                        ExecutionRefusal)
from .hl_transport import ORDER, read_order_answer
from .safety import Safety

#: Les quatre verbes du port gelé, plus la lecture que C2 exige et que
#: personne ne sert (`userFillsByTime`, §3.2). Toute autre méthode publique
#: sur ce port est un défaut, et un test l'énumère.
VERBS = ("place", "cancel", "order_status", "snapshot", "fills_by_time",
         "mark", "account_mode", "agent_role")

#: Les deux règles d'accusé, chaîne fermée (§3.4). `discarded` ne ment pas :
#: la réponse est enregistrée, et c'est l'EXÉCUTEUR qui ne la reçoit pas.
DELIVERY = ("kept", "discarded")

#: CE QU'UNE LECTURE DE PRIX VAUT COMME RÉFÉRENCE, chaîne fermée.
#:
#: Deux faits distincts, et les confondre est ce que le contrôle qualité a
#: reproché : le prix a été LU — il peut servir tout de suite à réduire le
#: risque —, et la lecture est PROUVÉE — le transcript porte sa question et
#: sa réponse, donc un lecteur peut refaire la dérivation. Une lecture non
#: prouvée reste un prix ; elle ne fonde pas une ouverture.
REFERENCE_PROVEN = "probante"
REFERENCE_UNPROVEN = "non probante"


#: L'INTENTION D'UNE SORTIE MINTÉE PAR L2. Elle n'est pas dans le plan et
#: ne peut pas y être : son identité porte l'instant du blocage. Elle est
#: écrite ici, une fois, plutôt que devinée à l'envoi.
L2_EXIT = MappingProxyType({"role": "close", "price_rule": "reduce_only_market",
                            "reduce_only": True, "delivery": "kept",
                            "tif": None})


class ProbePort:
    """Le port injecté dans l'`Executor` gelé.

    Il ne construit aucun signataire : il reçoit celui du câblage. Il ne
    décide d'aucune issue : il rend ce que les lecteurs gelés rendent, ou
    `UNKNOWN` quand la règle d'accusé jette la réponse.
    """

    def __init__(self, *, transport, recorder, plan):
        self._transport = transport
        self._recorder = recorder
        #: LES INTENTIONS PAR `cloid` — la règle d'ordre et la règle
        #: d'accusé se lisent du PLAN, jamais d'un paramètre : un port qui
        #: recevrait sa règle de l'appelant rendrait la conclusion que
        #: l'appelant voulait.
        self._by_cloid = {intention["cloid"]: intention
                          for step in plan for intention in step["intentions"]}
        #: LES IDENTITÉS DÉJÀ ÉMISES. Une intention est un `call place` au
        #: plus par tentative : le port ne relance pas, et il n'attend pas
        #: que L1 le lui interdise.
        self._sent = set()

    # -- le témoignage, en un seul endroit ------------------------------

    @property
    def broken(self) -> bool:
        """L'ÉTAT BRISÉ, RELU DE L'ENREGISTREUR — jamais tenu ici.

        Le contrôle qualité a demandé qu'une panne de témoin soit
        observable. Elle l'est déjà : `Recorder` se déclare `broken` à la
        première écriture impossible. Ce qui manquait est ce point d'accès,
        pas un second registre — deux sources du même fait divergent le
        jour où l'une bouge, et ce jour-là on ne sait plus laquelle croire,
        au moment précis où l'on a besoin de savoir.
        """
        return bool(getattr(self._recorder, "broken", False))

    def _begin(self, verb, arguments, *, adds_risk=False):
        """La ligne `call`, écrite AVANT l'appel — et la porte de §6.2.

        Ce qui RÉDUIT le risque part quoi qu'il arrive : une lecture ou une
        annulation bloquée par la panne de son propre journal transformerait
        une panne de témoin en exposition maintenue, au moment précis où
        l'on a besoin de la réduire.

        Ce qui AJOUTE du risque — une ouverture non reduce-only, un retrait
        — ne part PAS sans sa ligne écrite durablement, et la porte est
        celle que l'enregistreur tient (`may_call`), jamais une seconde que
        ce port aurait recopiée : une porte recopiée s'ouvre le jour où
        l'originale se ferme.
        """
        if adds_risk and not self._recorder.may_call(verb, reduce_only=False):
            raise ExecutionRefusal(
                f"le témoin ne peut plus écrire : `{verb}` ajoute du risque "
                f"et §6.2 ne le laisse pas partir sans trace")
        try:
            demande = self._recorder.call(verb, arguments)
        except Exception:                       # noqa: BLE001
            demande = None                      # le témoin s'est marqué brisé
        if adds_risk and demande is None:
            raise ExecutionRefusal(
                f"aucune ligne `call` durable pour `{verb}` : un ordre parti "
                f"sans trace est un ordre dont personne ne peut dire qu'il a "
                f"été demandé")
        return demande

    def _conclude(self, demande, answer) -> bool:
        """La ligne `answer`, et ce qu'elle vaut. `False` = NON PROUVÉ.

        L'appel a eu lieu et sa réponse est rendue — la bloquer ici ne
        rendrait rien à personne. Mais si la ligne n'est pas écrite, rien
        n'atteste ce que l'exchange a répondu, et le dire est le seul moyen
        qu'une issue non prouvée ne passe pas pour un succès.
        """
        if demande is None:
            return False
        try:
            ecrite = self._recorder.answer(call_seq=demande["seq"],
                                           capture="sdk_decoded", body=answer)
        except Exception:                       # noqa: BLE001
            ecrite = None                       # brisé, jamais levé vers L1
        return ecrite is not None

    def _witnessed(self, verb, arguments, call, *, adds_risk=False):
        """Ligne `call`, PUIS l'appel, PUIS la réponse — dans cet ordre."""
        demande = self._begin(verb, arguments, adds_risk=adds_risk)
        answer = call()
        return demande, answer, self._conclude(demande, answer)

    # -- les verbes signés ----------------------------------------------

    def place(self, order: dict) -> dict:
        """Envoie l'ordre, et applique les règles du plan.

        TROIS VALEURS, TROIS NOMS, JAMAIS CONFONDUS. Le
        `reference_mark_px` valorise et dimensionne ; le `limit_px` est le
        prix qui PART ; le `tif` est le comportement demandé. Les trois
        figurent dans la même ligne `call`, avec le `seq` de la lecture qui
        les fonde — et c'est cet écart, lisible, qui dit ce que la sonde a
        fait du prix qu'elle a lu.

        UNE INTENTION, UN `call place`, AU PLUS. Aucune relance,
        silencieuse ou non, quelle que soit la réponse : l'identité est
        déjà connue du journal, et L1 la refuserait — mais le port ne s'en
        remet pas à ce refus, il ne réessaie pas.

        AUCUN BOOLÉEN DANS LES ARGUMENTS. §3.4 les interdit hors le
        `reduce_only` d'une intention, et une ligne locale qui en porterait
        un serait refusée à l'écriture. Le `role` du plan dit la même chose
        sans en être un.
        """
        intention = self._by_cloid.get(order.get("cloid"))
        if intention is None:
            if not order.get("reduce_only"):
                raise ExecutionRefusal(
                    f"{order.get('cloid')!r} n'est dans aucune intention du "
                    f"plan : le port n'envoie aucune OUVERTURE que le plan "
                    f"n'a pas déclarée")
            # LA SORTIE QUE L2 MINTE, ET LE PLAN NE PEUT PAS LA DÉCLARER.
            #
            # `Safety._exit` dimensionne sur la position relue et donne à
            # son ordre une identité qui porte l'INSTANT DU BLOCAGE : elle
            # n'existe pas avant l'épisode qui la crée. La refuser rendait
            # « aucune position ne survit à un arrêt » FAUSSE dès qu'une
            # position existait — ce que le pilote a montré, et ce que les
            # tests de B1 ne montraient pas parce que leur ordre n'avait
            # jamais rempli.
            #
            # Ce n'est pas un trou dans la liste blanche : une sortie
            # reduce-only RÉDUIT le risque, et §6.2 les laisse toutes
            # passer. Ce que la liste ferme est une OUVERTURE que personne
            # n'a spécifiée, et elle la ferme toujours.
            # ET LA FRONTIÈRE EST RÉELLE, pas un drapeau. Un `reduce_only`
            # à taille arbitraire suffirait sinon à faire passer n'importe
            # quel ordre : on relit la position ACTUELLE et on refuse une
            # sortie que l'exchange ne porte pas. Le DIMENSIONNEMENT reste
            # à L2, qui le tient déjà depuis sa propre lecture fraîche ;
            # ce qui est vérifié ici est une BORNE, et rien d'autre.
            self._within_a_fresh_position(order)
            intention = L2_EXIT
        if order["cloid"] in self._sent:
            raise ExecutionRefusal(
                f"{order['cloid']} a déjà été émis dans cette tentative : "
                f"une intention est un `call place` au plus, et le port ne "
                f"relance pas")
        # LE SIGNATAIRE EST RÉSOLU AVANT QUE L'IDENTITÉ SOIT CONSOMMÉE.
        #
        # Une panne de signataire se produit AVANT que quoi que ce soit
        # puisse partir, et le transport gelé le dit lui-même : « rien n'a
        # été demandé à l'exchange, ce n'est pas un refus ». Marquer
        # l'identité là-dessus condamnerait l'intention pour une panne qui
        # n'a rien envoyé — et sur la clôture reduce-only, cela
        # condamnerait la mise à plat elle-même. C'est la SEULE exception
        # à « le `cloid` reste tenté », et elle s'arrête exactement là où
        # la certitude s'arrête : après l'envoi, l'issue est inconnue et
        # l'identité reste tenue.
        self._transport._signing()

        arguments = {"cloid": order["cloid"], "coin": order["coin"],
                     "side": order["side"], "qty": order["qty"],
                     "role": intention["role"],
                     "rule": intention["price_rule"]}
        envoi = dict(order)

        if not intention["reduce_only"]:
            # LA PORTE DE §6.2 SE DEMANDE EN PREMIER, avant même de lire un
            # prix. Une ouverture ne part pas sans trace : si l'enregistreur
            # ne peut plus écrire, la lecture serait faite pour rien, et
            # refuser plus loin ferait dépendre le refus d'un détail de la
            # dérivation plutôt que de la règle qui l'interdit.
            if not self._recorder.may_call("place", reduce_only=False):
                raise ExecutionRefusal(
                    f"le témoin ne peut plus écrire : une ouverture ajoute "
                    f"du risque et §6.2 ne la laisse pas partir sans trace "
                    f"({order['coin']})")
            # LE PRIX VIENT D'UNE LECTURE, ET D'UNE SEULE. Sans elle, rien
            # ne part : l'intention vaut `NOT_RUN`, zéro appel, et le
            # scénario est non mesuré (§6.1). Un prix inventé ferait partir
            # un ordre que personne ne peut recalculer.
            lu = self.mark(order["coin"])
            if lu["outcome"] != ACCEPTED:
                raise ExecutionRefusal(
                    f"aucun prix de marque lu pour {order['coin']} : "
                    f"l'intention ne part pas")
            if lu["reference"] != REFERENCE_PROVEN or lu["seq"] is None:
                raise ExecutionRefusal(
                    f"référence non probante pour {order['coin']} : sans la "
                    f"ligne `call` de la lecture, `reference_seq` ne "
                    f"rattache le prix envoyé à rien, et l'ouverture ne part "
                    f"pas")
            # LE FACTEUR SE LIT SUR LE `tif`, ET LA TABLE DÉCIDE. Un
            # ordre qui REPOSE s'éloigne du prix de marque ; un `Ioc` ne
            # repose jamais et doit viser le carnet, sinon il revient
            # annulé sans avoir rien pu apparier. Le port ne choisit pas :
            # il lit.
            facteurs = R.FACTOR_BY_TIF.get(intention["tif"])
            if facteurs is None:
                raise ExecutionRefusal(
                    f"`tif` {intention['tif']!r} sans facteur de prix "
                    f"déclaré : l'intention ne part pas, parce qu'un prix "
                    f"choisi au hasard serait un ordre qu'on ne peut pas "
                    f"recalculer")
            derive = size_and_price(
                lu["mark_px"], lu["sz_decimals"], order["side"],
                facteurs[order["side"]], R.MIN_NOTIONAL_USD)
            if derive is None:
                raise ExecutionRefusal(
                    f"arrondi impossible ou quantité sous le notionnel "
                    f"minimal pour {order['coin']} : l'intention ne part pas")
            envoi = {**envoi, "qty": derive["qty"],
                     "limit_px": derive["limit_px"]}
            arguments.update({"qty": derive["qty"],
                              "limit_px": derive["limit_px"],
                              "tif": intention["tif"],
                              "reference_mark_px": lu["mark_px"],
                              "reference_seq": lu["seq"]})

        self._sent.add(order["cloid"])
        demande, brut, _prouve = self._witnessed(
            "place", arguments, lambda: self._send(envoi, intention),
            adds_risk=not intention["reduce_only"])

        if intention["delivery"] == "discarded":
            # ADDENDUM 1.7 §4.2 — L'ACCUSÉ EST PERDU POUR L'EXÉCUTEUR, PAS
            # POUR LE TRANSCRIPT. La vraie réponse vient d'être écrite ; ce qui est
            # jeté, c'est sa remise. L1 journalise alors `undetermined`
            # sans `ack`, ce que le scénario a besoin d'observer.
            if demande is not None:
                try:
                    self._recorder.discard(demande["seq"])
                except Exception:               # noqa: BLE001
                    pass
            return {"outcome": UNKNOWN,
                    "why": "accusé jeté au port, règle du plan"}
        return brut

    def _within_a_fresh_position(self, order) -> None:
        """Une sortie non planifiée ne dépasse pas la position relue.

        La lecture est FRAÎCHE et elle est faite ici : se fier à la taille
        reçue reviendrait à croire l'appelant sur ce qu'il y a en face, et
        c'est précisément ce dont on doute quand on se met à plat. Une
        position illisible refuse la sortie — dimensionner sur une taille
        qu'on ne sait pas lire, c'est ouvrir une position en croyant en
        fermer une.
        """
        lu = self.snapshot()
        if lu.get("outcome") != ACCEPTED:
            raise ExecutionRefusal(
                "position illisible : une sortie non planifiée ne part pas "
                "sur une lecture qu'on ne tient pas")
        # L'EXPOSITION SE LIT PAR L'AUTORITÉ DE L2, pas par une seconde
        # lecture écrite ici. `exposure_of` rend INDÉTERMINÉ pour un coin
        # ABSENT de la lecture — lire zéro par défaut serait la manière la
        # plus discrète de déclarer plat ce qu'on n'a pas regardé.
        net = Safety.exposure_of(order.get("coin"), lu.get("positions") or [])
        quantite = order.get("qty")
        if net is UNDETERMINED or not isinstance(net, (int, float)) \
                or isinstance(net, bool):
            raise ExecutionRefusal(
                f"aucune position lue pour {order.get('coin')!r} — une "
                f"sortie non planifiée ne part pas sur un coin dont la "
                f"lecture ne dit rien")
        if not isinstance(quantite, (int, float)) or isinstance(quantite, bool) \
                or quantite <= 0:
            raise ExecutionRefusal(
                f"sortie non planifiée de quantité {quantite!r} — une taille "
                f"nulle ou illisible ne réduit rien")
        # LES QUATRE CONDITIONS, ET LE SENS EN FAIT PARTIE. Un `reduce_only`
        # du MÊME sens que la position l'AUGMENTE : borner la seule taille
        # laissait passer un ordre qui ouvre en croyant fermer, et c'est
        # exactement le laissez-passer que ce contrôle prétend refuser.
        if abs(net) <= 0 or order.get("side", 0) * net >= 0 \
                or quantite > abs(net) + 1e-9:
            raise ExecutionRefusal(
                f"sortie non planifiée de {quantite!r} en sens "
                f"{order.get('side')!r} sur {order.get('coin')!r} alors que "
                f"la position relue vaut {net} — un `reduce_only` n'est pas "
                f"un laissez-passer")

    def cancel(self, cloid: str, coin: str) -> dict:
        _demande, brut, _prouve = self._witnessed(
            "cancel", {"cloid": cloid, "coin": coin},
            lambda: self._transport.cancel(cloid, coin))
        return brut

    # -- les lectures ----------------------------------------------------

    def order_status(self, cloid: str) -> dict:
        _demande, brut, _prouve = self._witnessed(
            "orderStatus", {"cloid": cloid},
            lambda: self._transport.order_status(cloid))
        return brut

    def snapshot(self) -> dict:
        """La lecture d'état. Le transport gelé la fond en un appel ; le
        témoin l'écrit sous le verbe que §3.2 déclare pour elle."""
        _demande, answer, _prouve = self._witnessed(
            "clearinghouseState", {}, self._transport.snapshot)
        return answer

    def fills_by_time(self, start_ms: int) -> dict:
        """`userFillsByTime`, que C2 exige et que personne ne sert.

        Elle passe par le crochet `http` du transport gelé : c'est un seam
        qu'il expose déjà, donc aucun octet gelé n'est touché. Elle sert la
        LECTURE DES EXÉCUTIONS, jamais un prix — un fill est un prix passé.
        """
        body = {"type": "userFillsByTime",
                "user": self._transport.account_address,
                "startTime": start_ms}
        _demande, answer, _prouve = self._witnessed(
            "userFillsByTime", {"startTime": start_ms},
            lambda: self._transport._info(body))
        return {"outcome": ACCEPTED, "fills": answer} \
            if isinstance(answer, list) \
            else {"outcome": UNKNOWN, "why": "réponse de fills illisible"}

    # -- LE PRIX DE MARQUE, SEULE SOURCE ---------------------------------

    def account_mode(self, user: str) -> dict:
        """`userAbstraction` — le mode du compte, LU (addendum 1.6).

        Par le crochet `http` du transport gelé, donc avec son couple
        `call`/`answer` durable. Une réponse qui n'est pas une chaîne n'est
        pas un mode : `UNKNOWN`, jamais une valeur devinée."""
        _demande, answer, _prouve = self._witnessed(
            "userAbstraction", {"user": user},
            lambda: self._transport._info({"type": "userAbstraction",
                                           "user": user}))
        return {"outcome": ACCEPTED, "mode": answer} \
            if isinstance(answer, str) \
            else {"outcome": UNKNOWN, "why": "mode de forme inattendue"}

    def agent_role(self, user: str) -> dict:
        """`userRole` — le rôle d'une adresse et le compte auquel elle est
        rattachée. Elle établit un RATTACHEMENT, jamais les permissions
        effectives de retrait : `TESTNET_AUTHORIZATION_NOT_RUN` reste
        exact, et aucune lecture publique ne le remplace."""
        _demande, answer, _prouve = self._witnessed(
            "userRole", {"user": user},
            lambda: self._transport._info({"type": "userRole",
                                           "user": user}))
        if not isinstance(answer, dict):
            return {"outcome": UNKNOWN, "why": "rôle de forme inattendue"}
        data = answer.get("data")
        return {"outcome": ACCEPTED, "role": answer.get("role"),
                "of": (data or {}).get("user")
                if isinstance(data, dict) else None}

    def mark(self, coin: str) -> dict:
        """`metaAndAssetCtxs` — le prix de marque ET le pas, au même instant.

        Une seule réponse porte `szDecimals` (dans `universe[i]`) et
        `markPx` (dans `assetCtxs[i]`, même index). Un appel, une ligne
        `call`, une ligne `answer` : c'est ELLE qui les date. Deux verbes
        donneraient deux instants, et un dimensionnement fondé sur un pas
        lu à un moment et un prix lu à un autre ne se revérifie pas.

        Le champ est nommé : **`markPx`**, et rien d'autre. Un `midPx` ou
        un `oraclePx` de la même réponse n'est pas un prix de marque, et le
        dériver de l'un d'eux reviendrait à le renommer.
        """
        body = {"type": "metaAndAssetCtxs"}
        demande, answer, prouve = self._witnessed(
            "metaAndAssetCtxs", {"coin": coin},
            lambda: self._transport._info(body))
        lu = _read_mark(answer, coin)
        if lu is None:
            return {"outcome": UNKNOWN,
                    "why": f"aucun prix de marque lu pour {coin}"}
        # LE PRIX EST LU ; LA LECTURE EST-ELLE PROUVÉE ? Deux faits, et le
        # second ne se déduit pas du premier. Sans la question ET sa réponse
        # au transcript, aucun lecteur ne peut refaire la dérivation : le
        # prix reste utilisable pour RÉDUIRE le risque tout de suite, et il
        # ne fonde aucune ouverture. Rendre `seq` quand même ferait pointer
        # `reference_seq` vers une ligne que personne ne relira.
        return {"outcome": ACCEPTED,
                "reference": REFERENCE_PROVEN if prouve
                else REFERENCE_UNPROVEN,
                "seq": demande["seq"] if prouve else None, **lu}

    # -- l'ordre `resting`, la seule chose que la pile gelée ne sait pas --

    def _send(self, order: dict, intention: dict):
        """Le seul endroit où ce port construit quelque chose.

        Une clôture reduce-only est une neutralisation : elle emprunte le
        chemin gelé, celui que L2 utilise déjà. Une ouverture `resting` est
        un ordre LIMITE — que le transport gelé n'envoie pas — construit
        ici et signé par le signataire PARTAGÉ, jamais par un signataire
        que ce port aurait fabriqué.
        """
        if intention["reduce_only"]:
            try:
                return self._transport.place(order)
            except Exception as exc:            # noqa: BLE001
                # LA MÊME DOCTRINE QUE LE CHEMIN `resting`, ET C'EST LE
                # POINT. Le transport gelé classe déjà en « inconnu » ce qui
                # tombe après l'appel ; ce qu'il laisse passer, c'est ce qui
                # tombe autour. Laisser cette exception remonter ICI
                # imposerait à la mise à plat — le chemin le plus critique
                # qui soit — une doctrine que l'ouverture n'a pas, et
                # obligerait l'appelant à écrire deux codes pour un fait.
                return {"outcome": UNKNOWN,
                        "why": f"{type(exc).__name__} sur la clôture "
                               f"reduce-only"}
        signataire = self._transport._signing()
        try:
            brut = signataire.order(
                order["coin"], order["side"] > 0, order["qty"],
                order["limit_px"], {"limit": {"tif": intention["tif"]}},
                cloid=order["cloid"], reduce_only=False)
        except Exception as exc:                # noqa: BLE001
            # MÊME DOCTRINE QUE LE TRANSPORT GELÉ, et pour la même raison :
            # après l'appel, une exception ne distingue plus « rien n'est
            # parti » de « l'ordre est passé et la réponse s'est perdue ».
            # « Inconnu » est le seul verdict tenable.
            return {"outcome": UNKNOWN,
                    "why": f"{type(exc).__name__} sur l'ordre limite"}
        return read_order_answer(brut, verb=ORDER)


def _read_mark(answer, coin) -> "dict | None":
    """`markPx` et `szDecimals` d'un instrument, ou rien.

    Rien plutôt qu'un défaut : une réponse absente, illisible, sans
    l'instrument, à `markPx` non numérique ou sans `szDecimals` ne place
    rien. Ce n'est pas une rupture (§6.1) — le scénario vaut non mesuré, et
    la borne décide de la suite.
    """
    if not isinstance(answer, list) or len(answer) != 2:
        return None
    meta, contexts = answer
    univers = (meta or {}).get("universe")
    if not isinstance(univers, list) or not isinstance(contexts, list):
        return None
    for index, ligne in enumerate(univers):
        if not isinstance(ligne, dict) or ligne.get("name") != coin:
            continue
        if index >= len(contexts) or not isinstance(contexts[index], dict):
            return None
        pas, prix = ligne.get("szDecimals"), contexts[index].get("markPx")
        if not isinstance(pas, int) or isinstance(pas, bool) or pas < 0:
            return None
        try:
            prix = float(prix)
        except (TypeError, ValueError):
            return None
        if prix != prix or prix <= 0 or prix in (float("inf"),):
            return None
        return {"mark_px": prix, "sz_decimals": pas}
    return None


def size_and_price(mark_px: float, sz_decimals: int, side: int,
                   factor: float, min_notional: float) -> "dict | None":
    """La quantité et le prix limite, DÉRIVÉS de la lecture.

    LES DEUX RÈGLES DOCUMENTÉES, appliquées telles qu'elles sont écrites :

      - une taille est un multiple du pas `szDecimals` ; la quantité est le
        plus petit multiple dont le notionnel atteint le minimum AU PLUS
        PETIT des deux prix — celui de marque et celui qu'on envoie ;
      - un prix a au plus cinq chiffres significatifs et au plus
        `6 − szDecimals` décimales pour un perp, un entier étant toujours
        admis.

    `None` quand l'arrondi rend le prix nul ou la quantité inatteignable :
    l'intention ne part pas. Une contrainte qu'on ne peut pas satisfaire ne
    se satisfait pas toute seule.
    """
    limit = _round_price(mark_px * factor, sz_decimals)
    if limit is None or limit <= 0:
        return None
    # LE PRIX DE RÉFÉRENCE EST LE PLUS PETIT DES DEUX, ET C'EST TOUT LE
    # CORRECTIF. Au seul prix de marque, un ordre placé à la MOITIÉ de ce
    # prix part à la moitié du minimum et se fait rejeter à l'entrée ; au
    # seul prix limite, un ordre placé AU-DESSUS ouvre une POSITION sous
    # le minimum, et la clôture reduce-only part sur elle. Le `min` ferme
    # les deux sens sans avoir à savoir lequel s'applique.
    reference = min(mark_px, limit)
    pas = 10.0 ** (-sz_decimals)
    besoin = min_notional / reference
    multiples = math.ceil(besoin / pas - 1e-9)
    qty = round(multiples * pas, sz_decimals)
    if qty <= 0 or qty * reference < min_notional - 1e-9:
        return None
    return {"qty": qty, "limit_px": limit}


def _round_price(value: float, sz_decimals: int) -> "float | None":
    """Cinq chiffres significatifs au plus, `6 − szDecimals` décimales au
    plus. Un entier est toujours admis, quelle que soit sa longueur."""
    decimales = max(0, 6 - sz_decimals)
    arrondi = round(value, decimales)
    if arrondi == int(arrondi):
        return float(int(arrondi))
    entiers = len(str(abs(int(arrondi)))) if abs(arrondi) >= 1 else 0
    if entiers >= 5:
        return float(int(round(arrondi)))
    arrondi = round(arrondi, min(decimales, 5 - entiers))
    return arrondi if arrondi > 0 else None
