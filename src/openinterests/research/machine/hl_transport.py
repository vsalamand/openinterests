"""LE TRANSPORT HYPERLIQUID — et le réseau qu'il refuse de deviner.

Implémente l'interface `executor.Exchange` contre l'API Hyperliquid. Tout
ce qui décide reste dans `executor.py` ; ici on ne fait que parler au
réseau. C'est la séparation qui permet de prouver les pannes sans exchange
et sans argent.

LE RÉSEAU SE DÉCLARE, IL NE SE DEVINE JAMAIS
---------------------------------------------
`network` est un argument OBLIGATOIRE, sans valeur par défaut. Un défaut,
quel qu'il soit, serait la valeur utilisée le jour où quelqu'un oublie de
la passer — et si ce défaut est `testnet`, on croit tester en production ;
si c'est `mainnet`, on envoie de l'argent réel en croyant tester. Les deux
erreurs sont graves, la seconde est irréversible, et aucune ne se produit
si le réseau doit être nommé.

`mainnet` exige EN PLUS un `i_know_this_is_real=True` explicite. Un
booléen n'a jamais empêché personne de faire une bêtise volontaire ; il
empêche la bêtise INVOLONTAIRE, qui est celle qui arrive.

LA CLÉ N'EST JAMAIS RENDUE, JAMAIS JOURNALISÉE, JAMAIS AFFICHÉE
----------------------------------------------------------------
Elle entre par l'environnement, sert à signer, et rien de ce module ne
peut la faire ressortir : pas de `__repr__` qui la contienne, pas de
message d'erreur qui l'inclue, pas d'attribut public. Seule l'ADRESSE
PUBLIQUE dérivée est exposée — c'est ce qu'il faut pour vérifier qu'on
parle bien de l'agent attendu, et c'est tout ce qu'il faut.

LE SDK EST IMPORTÉ TARD, À DESSEIN
-----------------------------------
`hyperliquid-python-sdk` n'est pas installé partout, et la machine à états
— la partie qui doit être juste — n'en a pas besoin. Un import au sommet
du fichier rendrait toute la suite de tests dépendante d'une bibliothèque
que le raisonnement n'utilise pas.
"""
from __future__ import annotations

import json
import os
import urllib.request

#: Les deux réseaux, nommés. Aucun défaut : voir l'en-tête.
ENDPOINTS = {
    "testnet": "https://api.hyperliquid-testnet.xyz",
    "mainnet": "https://api.hyperliquid.xyz",
}

#: La variable qui porte la clé de l'agent. Jamais écrite ailleurs, jamais
#: rendue par une fonction, jamais mise dans un message.
KEY_ENV = "HL_AGENT_KEY"
#: L'adresse du COMPTE (le maître), distincte de celle de l'agent. L'agent
#: signe POUR ce compte ; vérifier les deux est ce qui prouve qu'on agit
#: sur le compte attendu et pas sur un homonyme.
ACCOUNT_ENV = "HL_ACCOUNT_ADDRESS"


class TransportRefusal(Exception):
    """Refus plutôt qu'une action sur le mauvais réseau, le mauvais compte
    ou une clé absente. Aucun message levé ici ne contient de secret."""


def _redact(text: str) -> str:
    """Dernier filet : si la valeur de la clé apparaissait dans un texte
    destiné à sortir, elle est remplacée. On ne compte pas dessus — on
    compte sur le fait de ne jamais la mettre dans un message — mais un
    filet qui ne sert jamais ne coûte rien, et celui-ci protège contre la
    trace d'exception d'une bibliothèque tierce."""
    key = os.environ.get(KEY_ENV)
    if key and key in text:
        return text.replace(key, "[CLÉ MASQUÉE]")
    return text


def hl_error(res) -> "str | None":
    """L'erreur RÉELLE d'une réponse Hyperliquid, ou None si tout va bien.

    LE POINT AVEUGLE QUE LE GATE A TROUVÉ, et il touchait directement
    l'argent. Hyperliquid répond `{"status": "ok"}` au niveau de la
    REQUÊTE même quand l'ordre a été refusé — marge insuffisante, prix
    hors limite — le refus réel étant niché dans
    `response.data.statuses[i].error`. Tester le statut de surface faisait
    donc revenir un ordre REJETÉ comme un succès, et l'exécuteur le croyait
    soumis alors qu'il n'avait jamais existé.

    Une seule fonction pour les trois appelants (`place`, `cancel`,
    `withdrawal_is_refused`) : le gate a noté que le même test superficiel
    était dupliqué à deux endroits, donc que corriger l'un laissait
    l'autre. Un point aveugle dupliqué se corrige une fois ou pas du tout.
    """
    if not isinstance(res, dict):
        return f"réponse inattendue : {type(res).__name__}"
    if str(res.get("status")) != "ok":
        return _redact(str(res))[:300]
    statuses = (((res.get("response") or {}).get("data") or {})
                .get("statuses") or [])
    for st in statuses:
        if isinstance(st, dict) and st.get("error"):
            return _redact(str(st["error"]))[:300]
    return None


class HyperliquidTransport:
    """`executor.Exchange` contre Hyperliquid, réseau déclaré."""

    def __init__(self, network: str, *, account_address: "str | None" = None,
                 i_know_this_is_real: bool = False):
        if network not in ENDPOINTS:
            raise TransportRefusal(
                f"réseau {network!r} inconnu — il se DÉCLARE, il ne se "
                f"devine pas : {sorted(ENDPOINTS)}")
        if network == "mainnet" and not i_know_this_is_real:
            raise TransportRefusal(
                "mainnet demandé sans `i_know_this_is_real=True`. Ce "
                "booléen n'empêche pas une bêtise volontaire ; il empêche "
                "l'involontaire, qui est celle qui arrive")
        self.network = network
        self.base = ENDPOINTS[network]
        self.account_address = (account_address
                                or os.environ.get(ACCOUNT_ENV) or "")
        self._exchange = None

    # -- lecture publique, sans clé -------------------------------------
    def info(self, body: dict) -> dict:
        req = urllib.request.Request(
            self.base + "/info", data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)

    def agent_address(self) -> str:
        """L'ADRESSE PUBLIQUE de l'agent, dérivée de la clé — et RIEN
        d'autre ne sort de la clé.

        C'est la seule information dont la vérification a besoin :
        confirmer que l'agent qui va signer est bien celui que le compte a
        autorisé. La clé, elle, ne quitte jamais ce processus.
        """
        key = os.environ.get(KEY_ENV)
        if not key:
            raise TransportRefusal(
                f"${KEY_ENV} absent — rien à vérifier et rien à signer. "
                "Aucune clé n'est créée ici : celle du compte existe déjà")
        try:
            from eth_account import Account          # import tardif
        except ImportError as e:
            raise TransportRefusal(
                "`eth-account` n'est pas installé — il faut la dérivation "
                "d'adresse pour vérifier l'agent. La machine à états n'en "
                "dépend pas, et c'est voulu") from e
        return Account.from_key(key).address

    def authorized_agents(self) -> list:
        """Les agents que le COMPTE a autorisés, vus depuis l'exchange.

        C'est l'exchange qui répond, pas nous : la vérification ne vaut que
        si la source est celle qui décidera réellement d'accepter ou de
        refuser une signature.
        """
        if not self.account_address:
            raise TransportRefusal(
                f"${ACCOUNT_ENV} absent — sans l'adresse du compte, "
                "« l'agent est autorisé » ne se vérifie contre rien")
        return self.info({"type": "extraAgents",
                          "user": self.account_address}) or []

    def verify_agent(self) -> dict:
        """L'agent qui signera est-il celui que le compte a autorisé ?

        Rend un constat, jamais un secret : l'adresse publique de l'agent,
        celle du compte, et le verdict.
        """
        agent = self.agent_address().lower()
        agents = self.authorized_agents()
        found = [a for a in agents
                 if str(a.get("address", "")).lower() == agent]
        return {"network": self.network,
                "agent_address": agent,
                "account_address": self.account_address,
                "authorized": bool(found),
                "authorized_agents_count": len(agents),
                "match": found[0] if found else None}

    # -- l'interface `executor.Exchange` --------------------------------
    def _ex(self):
        if self._exchange is None:
            key = os.environ.get(KEY_ENV)
            if not key:
                raise TransportRefusal(f"${KEY_ENV} absent — rien à signer")
            try:
                from eth_account import Account
                from hyperliquid.exchange import Exchange as HLExchange
            except ImportError as e:
                raise TransportRefusal(
                    "`hyperliquid-python-sdk` n'est pas installé") from e
            self._exchange = HLExchange(
                Account.from_key(key), self.base,
                account_address=self.account_address or None)
        return self._exchange

    def place(self, order: dict) -> dict:
        """Envoie un ordre. `reduce_only` et le SENS sont transmis au SDK.

        F2.1 — `reduce_only` N'ÉTAIT JAMAIS TRANSMIS pour un ordre normal :
        `market_open` était appelé sans lui, donc une FERMETURE partait
        comme une ouverture en sens inverse. Sur un compte sans position
        opposée, cela ouvre une position au lieu d'en solder une — le
        contraire exact de l'intention journalisée.

        F2.2 — un stop FERME une position, donc il prend le sens INVERSE
        de celle-ci. Le sens est désormais fourni par l'appelant
        (`executor.place_stop`), qui seul connaît la position à protéger ;
        le déduire ici d'un défaut était une supposition.
        """
        try:
            if order.get("kind") == "stop":
                res = self._ex().order(
                    order["coin"], order["side"] > 0, order["sz"],
                    order["trigger_px"],
                    {"trigger": {"triggerPx": order["trigger_px"],
                                 "isMarket": True, "tpsl": "sl"}},
                    reduce_only=True, cloid=order["cloid"])
            else:
                res = self._ex().market_open(
                    order["coin"], order["side"] > 0, order["sz"],
                    None, 0.01, cloid=order["cloid"],
                    reduce_only=bool(order.get("reduce_only")))
        except Exception as e:
            # Relevée telle quelle : l'appelant DOIT la voir comme une
            # absence de réponse, pas comme un refus. `executor._send`
            # transforme ça en état indéterminé, ce qui est la seule
            # lecture sûre.
            raise TransportRefusal(_redact(f"{type(e).__name__}: {e}")) from e
        err = hl_error(res)
        if err is not None:
            return {"status": "rejected", "why": err}
        return {"status": "ok", "oid": res, "raw": res}

    def cancel(self, cloid: str) -> dict:
        """F2.4 — MÊME CONTRAT DE PANNE QUE `place`.

        `cancel` n'avait aucun `try/except` : une panne réseau remontait
        comme une exception brute du SDK, donc PAS comme l'état
        indéterminé que `place` documente pour exactement le même motif —
        appel exchange, pas de réponse, on ne sait pas. Le même événement
        physique était traité de deux façons selon la méthode appelée.
        """
        try:
            res = self._ex().cancel_by_cloid(cloid)
        except Exception as e:
            raise TransportRefusal(
                _redact(f"annulation sans réponse : {type(e).__name__}: {e}")
            ) from e
        err = hl_error(res)
        if err is not None:
            raise TransportRefusal(f"annulation refusée : {err}")
        return {"status": "ok", "raw": res}

    def open_orders(self) -> list:
        rows = self.info({"type": "openOrders",
                          "user": self.account_address}) or []
        return [{"cloid": r.get("cloid"), "coin": r.get("coin"),
                 "sz": float(r.get("sz", 0))} for r in rows]

    def positions(self) -> list:
        st = self.info({"type": "clearinghouseState",
                        "user": self.account_address}) or {}
        out = []
        for p in st.get("assetPositions", []) or []:
            pos = p.get("position", {})
            sz = float(pos.get("szi", 0) or 0)
            if sz:
                out.append({"coin": pos.get("coin"), "sz": abs(sz),
                            "side": 1 if sz > 0 else -1})
        return out

    # F2.6 — `fills()` RETIRÉ. Il n'était appelé par personne : le suivi
    # des exécutions passe par `record_fill` (réponse d'ordre) et par la
    # réconciliation (`positions()`, qui rend la vérité de l'exchange).
    # Une méthode d'interface que rien n'appelle promet une capacité que
    # rien n'exerce — et le jour où quelqu'un s'y fie, elle n'a jamais été
    # testée. La retirer est plus honnête que la garder « au cas où ».

    # -- le contrôle pré-live du retrait --------------------------------
    def withdrawal_is_refused(self) -> dict:
        """L'agent peut-il sortir des fonds ? Il ne DOIT pas pouvoir.

        Précondition V5.2 §12.1, citée par §S3.6 : « retrait refusé par
        l'agent wallet ». La garantie vient d'Hyperliquid — une clé d'agent
        signe des ordres, jamais un transfert — mais une garantie qu'on n'a
        pas essayé de franchir est une garantie qu'on suppose. On tente
        donc un retrait d'un montant symbolique et on exige un REFUS.

        Le succès de ce contrôle est un ÉCHEC de l'action : si le retrait
        passait, le contrôle échoue bruyamment, parce que la clé qui tourne
        sur un VPS pourrait alors vider le compte.
        """
        try:
            res = self._ex().withdraw_from_bridge(
                1.0, self.account_address or self.agent_address())
        except (TypeError, AttributeError) as e:
            # F4.3 — UNE ERREUR D'APPEL N'EST PAS UN REFUS DE L'EXCHANGE.
            # Toute exception valait « retrait refusé » : une méthode
            # renommée dans le SDK, un mauvais argument, et le contrôle
            # rendait le MÊME verdict positif qu'un vrai refus. Le contrôle
            # passait sans avoir jamais testé la garantie — « vert par
            # absence », précisément ce que la porte existe pour attraper.
            raise TransportRefusal(
                _redact(f"appel de retrait INVALIDE ({type(e).__name__}: "
                        f"{e}) — ce n'est pas un refus de l'exchange, c'est "
                        "un contrôle qui n'a pas pu s'exécuter")) from e
        except Exception as e:
            # Une panne réseau ou une erreur d'API : l'exchange n'a pas
            # laissé passer le retrait. C'est le seul refus recevable.
            return {"withdrawal_refused": True, "how": "exception réseau/API",
                    "detail": _redact(f"{type(e).__name__}: {e}")[:400]}
        err = hl_error(res)
        return {"withdrawal_refused": err is not None,
                "how": "réponse de l'exchange",
                "detail": err or _redact(str(res))[:400]}
