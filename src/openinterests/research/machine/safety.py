"""LE COUPE-CIRCUIT ET LA SURVEILLANCE — posés SOUS le noyau, pas dedans.

`ROADMAP-V5.2.md` étape F : « … réconciliateur idempotent, **kill switch** ».
Ce module ajoute la partie que #407 avait déclarée absente, et il l'ajoute
sans rouvrir le noyau vérifié.

POURQUOI LE GARDE VIT AU NIVEAU DU TRANSPORT
----------------------------------------------
Un garde posé DANS l'exécuteur ne protège que les appelants qui passent par
cet exécuteur-là ; un appelant qui en construit un autre, ou qui parle au
transport directement, passe à côté. Posé SOUS lui, le garde voit tout ce
qui part, quelle que soit la porte empruntée. La garantie devient
structurelle au lieu d'être une politesse, et `execution.py` — dont chaque
propriété a été mesurée — n'est pas touché.

RÉDUIRE NE SE LIT PAS SUR LE DRAPEAU `reduce_only`
----------------------------------------------------
Un ordre du même sens que la position l'augmente. Un ordre plus grand
qu'elle la retourne, donc l'augmente de l'autre côté. Le seul juge est la
POSITION QUE L'EXCHANGE PORTE VRAIMENT, lue dans la même opération. C'est
pourquoi le garde lit, et ne se fie à aucun état conservé.

ABSENT, ILLISIBLE OU TRONQUÉ SIGNIFIE ARMÉ
--------------------------------------------
Un VPS remis à zéro n'a pas d'état ; un journal coupé par un arrêt brutal
n'en a plus. Les deux se lisent ARMÉ. Le sens de la panne est toujours le
même : vers l'armement, jamais vers l'autorisation.

Et le refus de lire ne se rattrape pas en silence : l'état rendu porte
`needs_recovery`, sans quoi le journal resterait cassé sans que personne
l'apprenne — un vert par absence retourné.

LA SURVEILLANCE NE DÉPEND D'AUCUN SERVICE
-------------------------------------------
L'expiration se lit sur le journal et sur l'heure, dans le processus qui
veut agir. Aucun appel réseau, aucun ordonnanceur, aucune Action : un quota
épuisé ou un service en panne ne peut donc pas faire ressembler le silence
à la santé. Un exécuteur muet ne peut plus rien envoyer, parce que c'est
lui qui constate son propre silence au moment d'agir.
"""
from __future__ import annotations

import json
import time

from .execution import (ACCEPTED, ExecutionRefusal, Journal, rebuild,
                        write_durably)

ARMED = "ARMED"
DISARMED = "DISARMED"

#: Vocabulaire du journal du coupe-circuit. Fermé, comme celui du noyau.
EVENTS = ("arm", "disarm", "beat")

_EPS = 1e-12


def reduces_exposure(order: dict, net: float) -> bool:
    """Cet ordre fait-il DÉCROÎTRE le risque, vu la position réelle ?

    Les trois conditions sont indissociables : `reduce_only`, un sens
    OPPOSÉ à la position, et une quantité qui ne la dépasse pas. Retirer
    l'une des trois laisse passer un ordre qui augmente l'exposition sous
    un drapeau qui prétend le contraire.
    """
    if not order.get("reduce_only"):
        return False
    if not isinstance(net, (int, float)) or abs(net) <= _EPS:
        return False
    side = 1 if (order.get("side") or 0) > 0 else -1
    if side * net >= 0:
        return False
    return float(order.get("qty") or 0.0) <= abs(net) + _EPS


class Switch:
    """Le coupe-circuit, dans son propre journal durable.

    Son fichier est distinct de celui des ordres : « aucun état » doit
    pouvoir signifier ARMÉ sans dépendre de l'existence d'un journal
    d'ordres, et un coupe-circuit qui ne se lit que si les ordres se lisent
    serait un coupe-circuit inutilisable au pire moment.

    L'écriture passe par la primitive du noyau — une seule garantie de
    durabilité pour toute la machine.
    """

    def __init__(self, path, *, max_silence_s: int):
        self.journal = Journal(path)
        self.path = self.journal.path
        self.max_silence_s = max_silence_s

    # -- lecture -------------------------------------------------------
    def records(self) -> list:
        """Les enregistrements, ou un refus si le journal est illisible."""
        lines = self.journal.read()
        for n, line in enumerate(lines, 1):
            if line.get("event") not in EVENTS:
                raise ExecutionRefusal(
                    f"{self.path}:{n} événement de coupe-circuit inconnu "
                    f"{line.get('event')!r}")
        return lines

    def state(self, now: "int | None" = None) -> dict:
        """ARMÉ ou DÉSARMÉ, et pourquoi.

        Trois chemins mènent à ARMÉ, et c'est voulu : aucun état, un état
        illisible, ou un silence trop long. Un seul mène à DÉSARMÉ : une
        décision explicite ET une surveillance vivante.
        """
        now = int(time.time()) if now is None else now
        try:
            records = self.records()
        except ExecutionRefusal as refusal:
            return {"state": ARMED, "needs_recovery": True,
                    "why": f"état illisible ({refusal}) — reprise nécessaire "
                           "avant toute action", "silence_s": None}
        if not records:
            return {"state": ARMED, "needs_recovery": False, "silence_s": None,
                    "why": "aucun état de coupe-circuit — un état absent n'a "
                           "jamais autorisé quoi que ce soit"}

        decision = None
        last_beat = None
        for record in records:
            if record["event"] in ("arm", "disarm"):
                decision = record
            elif record["event"] == "beat":
                last_beat = record.get("t")

        if decision is None or decision["event"] == "arm":
            return {"state": ARMED, "needs_recovery": False,
                    "silence_s": None if last_beat is None else now - last_beat,
                    "why": (decision or {}).get("why") or "jamais désarmé"}

        silence = None if last_beat is None else now - last_beat
        if silence is None or silence > self.max_silence_s:
            return {"state": ARMED, "needs_recovery": False,
                    "silence_s": silence,
                    "why": ("aucun battement journalisé — absent n'est pas "
                            "frais" if silence is None else
                            f"silence de {silence}s > {self.max_silence_s}s : "
                            "un exécuteur muet peut tenir une position que "
                            "personne ne surveille")}
        return {"state": DISARMED, "needs_recovery": False,
                "silence_s": silence, "why": decision.get("why")}

    # -- écriture ------------------------------------------------------
    def _append(self, record: dict) -> dict:
        if record["event"] not in EVENTS:
            raise ExecutionRefusal(f"événement inconnu {record['event']!r}")
        record.setdefault("t", int(time.time()))
        write_durably(
            self.path,
            json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n",
            append=True)
        return record

    def arm(self, why: str, now: "int | None" = None) -> dict:
        return self._append({"event": "arm", "why": why,
                             **({} if now is None else {"t": now})})

    def beat(self, now: "int | None" = None) -> dict:
        """Le signe de vie. Son ABSENCE est ce qui arme — pas sa présence
        qui autorise."""
        return self._append({"event": "beat",
                             **({} if now is None else {"t": now})})

    def disarm(self, *, why: str, authorisation: str,
               now: "int | None" = None) -> dict:
        """Désarmer : autoriser, écrire durablement, PUIS RELIRE.

        C'est la seule opération qui rend du risque possible. Elle exige
        donc d'être nommée — une autorisation vide n'en est pas une — et
        elle n'est acquise que lorsqu'une relecture retrouve sa trace. Sans
        cette relecture, on croirait désarmé un état que le disque ne porte
        pas, ou que personne ne peut plus lire.

        L'état RENDU peut rester ARMÉ malgré un désarmement réussi : le
        silence de la surveillance arme indépendamment de cette décision,
        et les deux conditions ne se remplacent pas.
        """
        if not str(authorisation or "").strip():
            raise ExecutionRefusal(
                "désarmement sans autorisation nommée — la seule opération "
                "qui rend du risque possible ne se fait pas anonymement")
        self._append({"event": "disarm", "why": why,
                      "authorisation": authorisation,
                      **({} if now is None else {"t": now})})
        for record in reversed(self.records()):     # la RELECTURE, obligatoire
            if record["event"] in ("arm", "disarm"):
                if record["event"] == "disarm":
                    return self.state(now)
                break
        raise ExecutionRefusal(
            "désarmement écrit mais NON confirmé par la relecture — l'état "
            "reste armé, et le journal doit être repris avant toute action")


class GuardedTransport:
    """Le transport, sous coupe-circuit.

    Il implémente le même port que le transport qu'il enveloppe — `place`,
    `cancel`, `snapshot` — donc il se glisse sous n'importe quel exécuteur
    sans que celui-ci sache qu'il est là.

    Désarmé, il ne fait RIEN : pas de lecture supplémentaire, pas de
    latence, pas de décision. Un garde qui coûte quand il ne protège pas
    finit par être retiré.
    """

    def __init__(self, inner, *, switch: Switch, order_journal: Journal,
                 now=None):
        self.inner = inner
        self.switch = switch
        self.order_journal = order_journal
        self._now = now or (lambda: int(time.time()))

    # -- lecture : jamais entravée -------------------------------------
    def snapshot(self) -> dict:
        return self.inner.snapshot()

    # -- envoi ---------------------------------------------------------
    def place(self, order: dict) -> dict:
        verdict = self.switch.state(now=self._now())
        if verdict["state"] == DISARMED:
            return self.inner.place(order)
        net = self._fresh_net(order.get("coin"))
        if not reduces_exposure(order, net):
            raise ExecutionRefusal(
                f"coupe-circuit ARMÉ ({verdict['why']}) — cet ordre "
                f"n'allège pas la position réelle ({net}) : "
                f"reduce_only={order.get('reduce_only')}, "
                f"side={order.get('side')}, qty={order.get('qty')}. Aucune "
                "exposition nouvelle ne part sous armement ; une sortie qui "
                "réduit vraiment, si")
        return self.inner.place(order)

    # -- annulation ----------------------------------------------------
    def cancel(self, cloid: str, coin: str) -> dict:
        """Annuler un ordre en vol RÉDUIT le risque : toujours permis.

        Annuler un STOP PROTECTEUR l'augmente : la position se retrouve
        nue. Ce n'est permis que sur position plate, ou lorsqu'un
        remplaçant a DÉJÀ été accepté — jamais l'inverse, qui ouvrirait
        précisément la fenêtre qu'on cherche à ne pas ouvrir.

        La règle ne dépend pas de l'armement : une fenêtre nue coûte la
        même chose des deux côtés du coupe-circuit.
        """
        if not self._is_protective(cloid):
            return self.inner.cancel(cloid, coin)
        net = self._fresh_net(coin)
        if abs(net) <= _EPS:
            return self.inner.cancel(cloid, coin)
        if self._replacement_accepted_after(cloid, coin):
            return self.inner.cancel(cloid, coin)
        raise ExecutionRefusal(
            f"{cloid} protège une position de {net} sur {coin} — la retirer "
            "ouvrirait une fenêtre nue. Elle ne se retire que position plate, "
            "ou après qu'un remplaçant a été ACCEPTÉ")

    # -- la lecture fraîche, une par décision --------------------------
    def _fresh_net(self, coin) -> float:
        """La position réelle, lue MAINTENANT et utilisée une seule fois.

        Réussie, non ambiguë, obtenue dans cette opération : une
        autorisation fondée sur une lecture d'un cycle antérieur est une
        autorisation fondée sur une position qui n'existe peut-être plus.
        """
        answer = self.inner.snapshot()
        if not isinstance(answer, dict) or answer.get("outcome") != ACCEPTED:
            raise ExecutionRefusal(
                "coupe-circuit ARMÉ et lecture de l'exchange inexploitable — "
                "sans elle, rien ne dit si cet ordre réduit ou augmente")
        for row in answer.get("open") or []:
            if not row.get("cloid") and row.get("coin") == coin:
                raise ExecutionRefusal(
                    f"{coin} porte un ordre vivant sans identifiant "
                    "exploitable : son exposition n'est pas mesurable, donc "
                    "aucun ordre ne part")
        for row in answer.get("positions") or []:
            if row.get("coin") == coin:
                return float(row.get("net") or 0.0)
        return 0.0

    # -- ce que le journal d'ordres dit des protections ----------------
    def _order_lines(self) -> list:
        try:
            return self.order_journal.read()
        except ExecutionRefusal:
            return None                       # illisible : on ne conclut rien

    def _is_protective(self, cloid: str) -> bool:
        lines = self._order_lines()
        if lines is None:
            return True                       # dans le doute, on protège
        try:
            order = rebuild(lines).get(cloid)
        except ExecutionRefusal:
            return True
        return bool(order) and order.get("kind") == "stop"

    def _replacement_accepted_after(self, cloid: str, coin: str) -> bool:
        """Un stop plus récent, sur le même coin, ACCEPTÉ par l'exchange.

        L'événement `stop` du noyau n'est écrit qu'après un accusé accepté :
        sa seule présence est donc la preuve cherchée.
        """
        lines = self._order_lines()
        if lines is None:
            return False
        seen_old = False
        for line in lines:
            if line.get("event") != "stop" or line.get("coin") != coin:
                continue
            if line.get("cloid") == cloid:
                seen_old = True
            elif seen_old:
                return True
        return False


def replace_protection(executor, *, coin: str, boundary: int,
                       trigger_px: float, old_cloid: str) -> dict:
    """Remplacer un stop SANS jamais ouvrir de fenêtre nue.

    L'ordre est le seul qui tienne : **poser le nouveau, obtenir son accusé
    accepté, puis seulement annuler l'ancien.** L'inverse laisse la position
    sans protection entre les deux appels, et c'est exactement l'instant où
    un mouvement violent la trouve.

    Si l'exchange n'accepte pas le remplaçant — deux stops simultanés
    refusés, marge, prix hors bornes — l'ANCIEN EST CONSERVÉ et le rapport
    dit qu'aucun remplacement automatique sûr n'est possible. Une mise à
    plat reste proposable à l'opérateur ; elle ne se décide pas ici.
    """
    try:
        new = executor.protect(coin=coin, boundary=boundary,
                               trigger_px=trigger_px)
    except ExecutionRefusal as refusal:
        return {"replaced": False, "still_protected_by": old_cloid,
                "why": f"le remplaçant n'a pas pu être posé ({refusal}) — "
                       "l'ancien stop est conservé"}
    if new.get("outcome") != ACCEPTED:
        return {"replaced": False, "still_protected_by": old_cloid,
                "why": "l'exchange n'a pas accepté le remplaçant — aucun "
                       "remplacement automatique sûr n'est possible ; "
                       "l'ancien stop est conservé et la position reste "
                       "protégée"}
    executor.cancel_order(old_cloid)
    return {"replaced": True, "new_cloid": new["cloid"],
            "old_cloid": old_cloid}
