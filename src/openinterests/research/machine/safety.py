"""LA COUCHE DE SÛRETÉ — mise à plat, coupe-circuit, surveillance minimale.

`MACHINE-V2.md` §2ter.2.6 *(a)–(g)*, §2quater.2.6, lot **L2** de §2quater.6.
Elle se pose AU-DESSUS du noyau vérifié : elle n'ouvre aucun chemin nouveau
vers l'exchange, elle n'utilise que les verbes que le noyau expose déjà.

AUCUNE LIGNE DE CODE DE LA LIVRAISON REJETÉE (#409) N'EST REPRISE. Ses trois
constats sont ici des propriétés testées :

  1. un coin absent des positions LUES → refus, jamais « plat »
     (`exposure_of`) ;
  2. un ordre absent de la relecture du journal → jamais présumé
     inoffensif : on ne peut pas le neutraliser, donc on ne peut pas
     déclarer plat ;
  3. **un seul prédicat « est un stop »**, et il vit dans le noyau
     (`execution.is_a_stop`), partagé par le transport, la relecture et
     cette couche.

LA QUESTION N'EST PAS « LA POSITION EST-ELLE NULLE ? »
-------------------------------------------------------
C'est « existe-t-il encore une intention non reduce-only capable de créer
une position ? ». Le contre-exemple de la spec le montre en cinq temps :
intention écrite, ordre accepté, accusé perdu, `orderStatus` rend
`unknownOid`, position lue nulle, sortie reduce-only qui ne fait rien —
puis l'ordre d'ouverture toujours vivant se remplit. Une position existe
alors que la machine se croit plate ET bloquée.

D'où l'ordre, et il ne se réarrange pas : **bloquer, inventorier,
neutraliser, réconcilier, relire**.

CE QUE CETTE COUCHE NE FAIT PAS
--------------------------------
Ni sonde testnet, ni porte pré-live, ni runner canary : L3 et L4. Elle
n'appelle pas `scheduleCancel` — le dead man's switch de l'exchange n'est
« ni supposé disponible ni supposé suffisant » (§2ter.2.6 *(g)*).

ET LA LIMITE, REPRISE COMME FAIT
---------------------------------
Si le processus meurt avec une position ouverte, AUCUN composant ne détecte
l'expiration. La garantie n'est pas une surveillance proactive : c'est une
chaîne — stop posé chez l'exchange, battement périmé, coupe-circuit armé,
réconciliation au redémarrage. Un fail-safe à la reprise, et il est écrit
ici pour que personne ne le découvre dans un diff.
"""
from __future__ import annotations

import json
import time

from .execution import (ExecutionRefusal, TransportUnavailable, UNDETERMINED,
                        RECONCILED, STATUS_LIVE, client_id, is_a_stop,
                        write_durably)

_EPS = 1e-12


class Safety:
    """Le coupe-circuit, la mise à plat et la surveillance, au-dessus d'un
    `Executor`.

    L'horloge est un PARAMÈTRE : un test qui dort est un test qui ment sur
    ce qu'il mesure, et une cadence qu'on ne peut pas avancer à la main ne
    se prouve qu'en attendant.
    """

    def __init__(self, executor, *, cadence_s: float = 60.0, now=time.time):
        self.executor = executor
        self.cadence_s = float(cadence_s)
        self._now = now
        #: Le battement vit À CÔTÉ du journal, pas dedans : le journal
        #: porte les faits d'ordres, et son vocabulaire est fermé aux deux
        #: bouts. Y verser un battement par cadence noierait les intentions
        #: sous des lignes qui ne décident de rien.
        self.beat_path = executor.journal.path.with_name(
            executor.journal.path.name + ".beat")

    # ------------------------------------------------------ le coupe-circuit

    def armed(self) -> bool:
        """Armé ? ABSENT / ILLISIBLE / TRONQUÉ = ARMÉ.

        L'état vient du journal. Si le journal ne se lit pas, on ne sait
        pas — et « je ne sais pas » vaut armé : c'est le seul sens qui ne
        coûte rien quand on se trompe.
        """
        try:
            return bool(self.executor.blocked())
        except ExecutionRefusal:
            return True

    def arm(self, why: str) -> dict:
        """§2ter.2.6 *(a)* — L'ARMEMENT PRÉCÈDE TOUT.

        La ligne est durable AVANT que quoi que ce soit d'autre parte. Un
        armement écrit après la première annulation laisserait une fenêtre
        pendant laquelle une intention nouvelle pourrait encore sortir.

        Elle est écrite MÊME SI la machine est déjà armée : la ligne
        n'établit pas l'état — l'état est armé par défaut — elle date la
        DÉCISION. C'est elle qui identifie l'épisode de mise à plat, et
        deux épisodes qui partageraient une date partageraient l'identité
        de leurs sorties (P8 en refuserait la seconde).
        """
        record = self.executor.journal.append({
            "event": "block", "why": why,
            "candidate": self.executor.candidate})
        return {"armed": True, "at": record["t"]}

    def disarm(self, why: str) -> dict:
        """Le coupe-circuit ne se lève QUE par son verbe (§2ter.2.5). Une
        réconciliation qui se passe bien ne le lève pas : elle n'a pas
        d'autorité pour ça."""
        self.executor.journal.append({
            "event": "unblock", "why": why,
            "candidate": self.executor.candidate})
        return {"armed": False}

    # ---------------------------------------------------------- le battement

    def beat(self) -> dict:
        """Un battement durable. C'est la seule trace qu'un processus
        vivait ; son absence est la seule trace qu'il est mort."""
        return self._write_beat(self._now(), self._since())

    def last_beat(self) -> "float | None":
        state = self._beat_state()
        at = state.get("at")
        return float(at) if isinstance(at, (int, float)) \
            and not isinstance(at, bool) else None

    def stale(self) -> bool:
        """Périmé ? Jamais battu, illisible, ou plus vieux qu'une cadence.
        Les trois disent la même chose : on ne peut pas établir que le
        processus vivait."""
        last = self.last_beat()
        return last is None or (self._now() - last) > self.cadence_s

    def _beat_state(self) -> dict:
        try:
            state = json.loads(self.beat_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return state if isinstance(state, dict) else {}

    def _since(self) -> dict:
        since = self._beat_state().get("unprotected_since")
        return dict(since) if isinstance(since, dict) else {}

    def _write_beat(self, at, since) -> dict:
        record = {"at": at, "unprotected_since": since}
        write_durably(self.beat_path,
                      json.dumps(record, sort_keys=True) + "\n")
        return record

    # ------------------------------------------------------- ce qu'on lit

    @staticmethod
    def exposure_of(coin, rows):
        """L'exposition d'un coin dans une lecture de positions — ou
        `UNDETERMINED` s'il n'y est pas.

        PREMIER CONSTAT DE #409 : un coin absent des positions lues est un
        coin dont cette lecture ne dit rien. Le lire `0` par défaut est la
        manière la plus discrète de déclarer plat ce qu'on n'a pas regardé.
        Confronté au livre, c'est le livre qui tranche : s'il porte une
        exposition et que la lecture l'ignore, l'état est INDÉTERMINÉ.
        """
        for row in rows:
            if row.get("coin") == coin:
                return row.get("net")
        return UNDETERMINED

    def protections(self) -> list:
        """Les coins qu'un stop vivant couvre, selon le journal seul."""
        return self.executor.protected()

    def outstanding(self) -> list:
        """§2ter.2.6 *(f)* — TOUT `oid` CONNU QUI N'EST PAS TERMINAL ET
        RÉCONCILIÉ, **reduce-only compris**.

        C'est une question DIFFÉRENTE de celle de l'inventaire, et les
        confondre a coûté une reproduction : l'inventaire dit ce qu'il faut
        NEUTRALISER — donc les seules intentions capables de créer une
        exposition —, tandis que *(f)* exige que chaque `oid` connu soit
        terminal et réconcilié, et qu'aucune intention ne soit en vol. Un
        stop reduce-only encore `open` chez l'exchange ne crée aucune
        exposition, et c'est pourtant une intention en vol.

        On n'invente pas de terminalité : tant qu'un tel ordre subsiste,
        l'état reste INDÉTERMINÉ et le coupe-circuit armé.
        """
        return sorted(
            cloid for cloid, order in self.executor.orders().items()
            if not (order["phase"] == RECONCILED and not order["undetermined"]))

    def inventory(self) -> list:
        """§2ter.2.6 *(b)* — LES ORDRES POTENTIELLEMENT VIVANTS.

        Toute intention journalisée NON reduce-only dont l'issue n'est pas
        **positivement terminale ET réconciliée**. La liste vient du
        journal, jamais de `openOrders` seul : le plafond et la complétude
        des ordres ouverts ne sont pas documentés (classe D), donc leur
        silence n'établit rien.

        Une réponse à une annulation ne suffit pas non plus à en sortir un
        ordre : `closed` sans réconciliation reste dans la liste.
        """
        out = []
        for cloid, order in sorted(self.executor.orders().items()):
            if order["reduce_only"]:
                continue                     # ne peut que réduire
            if order["phase"] == RECONCILED and not order["undetermined"]:
                continue                     # positivement terminal
            out.append(cloid)
        return out

    # -------------------------------------------------------- la mise à plat

    def flatten(self, why: str) -> dict:
        """LE PROTOCOLE §2ter.2.6, DANS SON ORDRE — et l'ordre est la preuve.

        *(a)* armer, durablement ; *(b)* inventorier depuis le journal ;
        *(c)* neutraliser chaque ordre par `cancelByCloid` ; *(d)*
        réconcilier APRÈS la neutralisation ; *(e)* sortir en reduce-only,
        dimensionné par la position relue ; *(f)* ne déclarer plat qu'à
        quatre conditions, sinon INDÉTERMINÉ et BLOCK maintenu.
        """
        self.arm(why)                                             # (a)
        report = {"armed": True, "why": why, "flat": False,
                  "state": "undetermined", "inventory": self.inventory()}

        for cloid in report["inventory"]:                         # (c)
            self._neutralise(cloid)

        reading = self._reconcile()                               # (d)
        if reading is not None:
            self._exit(reading)                                   # (e)
            reading = self._reconcile()

        return self._verdict(report, reading)                     # (f)

    def _neutralise(self, cloid) -> None:
        """§2ter.2.6 *(c)* — envoyer l'annulation, et n'en RIEN conclure.

        `success` est un accusé à réconcilier ; l'erreur documentée couvre
        trois faits contraires sous une seule chaîne ; une réponse absente
        ou illisible ne prouve rien. La seule chose qu'on écrit ici est
        qu'on a essayé.
        """
        order = self.executor.orders().get(cloid)
        if order is None:
            return
        try:
            self.executor.cancel_order(cloid)
        except (ExecutionRefusal, TransportUnavailable):
            pass                    # aucune réponse ne libère un ordre
        self.executor.journal.append({
            "event": "neutralise", "cloid": cloid, "coin": order["coin"],
            "candidate": self.executor.candidate,
            "why": "annulation envoyée — son issue ne conclut rien"})

    def _reconcile(self) -> "list | None":
        """La lecture qui compte, et elle vient APRÈS. Rend les positions
        relues, ou `None` si l'exchange n'est pas exploitable."""
        try:
            self.executor.reconcile()
            # LA MÊME LECTURE VALIDÉE QUE LE NOYAU, jamais la réponse brute
            # du transport : le port est injecté, et une couche qui relit
            # par un autre chemin conclurait un jour sur une réponse que le
            # noyau aurait refusée.
            return self.executor.reading()["positions"]
        except (ExecutionRefusal, TransportUnavailable):
            return None

    def _exit(self, positions) -> None:
        """§2ter.2.6 *(e)* — la sortie, dimensionnée par la position relue.

        Son identité porte l'instant du blocage : dans un même épisode de
        mise à plat, une intention de sortie par coin, jamais renvoyée
        (P8). Un nouvel épisode, un nouveau `block`, une nouvelle identité.
        """
        episode = self._episode()
        for row in positions or []:
            net = row["net"]                 # la lecture est déjà validée
            if abs(net) <= _EPS:
                continue
            try:
                self.executor.close_position(coin=row["coin"],
                                             boundary=episode)
            except (ExecutionRefusal, TransportUnavailable):
                pass                         # l'échec se lit en (f)

    def _episode(self) -> int:
        """L'instant du dernier `block` : l'identité de cet épisode."""
        blocks = [ln for ln in self.executor.journal.read()
                  if ln["event"] == "block"]
        return int(blocks[-1]["t"]) if blocks else 0

    def _verdict(self, report, positions) -> dict:
        """§2ter.2.6 *(f)* — QUATRE CONDITIONS, ET ELLES SE TIENNENT TOUTES.

        Aucun ordre non reduce-only potentiellement vivant ; chaque `oid`
        connu dans un statut terminal réconcilié avec ses fills ; la
        position relue nulle sur TOUS les coins ; aucune intention en vol.
        Sinon : INDÉTERMINÉ, BLOCK maintenu, publié comme tel — jamais
        « plat ».
        """
        report["still_live"] = self.inventory()
        report["outstanding"] = self.outstanding()
        book = self.executor.exposure()
        report["undetermined_coins"] = sorted(
            coin for coin, net in book.items() if net is UNDETERMINED)
        report["armed"] = self.armed()

        # UNE SEULE CONDITION, PARCE QU'IL N'Y A QU'UNE VÉRITÉ. `still_live`
        # est un sous-ensemble strict de `outstanding` — un ordre non
        # reduce-only potentiellement vivant est, par construction, un `oid`
        # connu qui n'est ni terminal ni réconcilié. Tester les deux serait
        # deux expressions pour un seul fait, et la campagne l'a vu : la
        # mutation qui retirait `still_live` ne faisait rougir personne.
        # Le rapport, lui, garde les deux listes : elles ne disent pas la
        # même chose à l'opérateur — l'une nomme ce qu'on a neutralisé,
        # l'autre ce qui reste à établir.
        if report["outstanding"] or report["undetermined_coins"]:
            return report
        if positions is None:
            return report                    # lecture inexploitable
        for coin, ours in sorted(book.items()):
            theirs = self.exposure_of(coin, positions)
            if theirs is UNDETERMINED:
                # Le coin n'est pas dans la lecture : elle ne dit rien de
                # lui. Ce n'est « plat » que si notre livre le dit aussi.
                if abs(ours) > _EPS:
                    return report
            elif abs(theirs) > _EPS:
                return report
        for row in positions:
            if abs(row["net"]) > _EPS:
                return report                # un coin que le livre ignore

        report["flat"] = True
        report["state"] = "flat"
        return report

    # ------------------------------------------------------ la surveillance

    def recover(self) -> dict:
        """AU REDÉMARRAGE : ARMER AVANT TOUTE ACTION, PUIS RÉCONCILIER.

        Aucune ouverture ne précède la réconciliation — le garde de *(a)*
        s'en charge, et il est posé avant le premier appel réseau. La
        protection n'est pas PRÉSUMÉE parce qu'un stop figure dans les
        ordres ouverts : la présence d'un `cloid` là-bas n'est pas
        documentée, et un `oid` vivant se lit par `orderStatus` (classe A).
        """
        self.arm(why="reprise après arrêt")
        report = {"armed": True, "flattened": False,
                  "protected": [], "unprotected": []}
        if self._reconcile() is None:
            return report

        report["protected"] = self._established()
        report["unprotected"] = [c for c in self.executor.unprotected()
                                 if c not in report["protected"]]
        self._write_beat(self._now(), self._since())
        return report

    def _established(self) -> list:
        """Les protections POSITIVEMENT établies : un stop dont l'exchange
        dit lui-même qu'il est vivant. Un stop listé parmi les ordres
        ouverts ne suffit pas — c'est un fait de classe B."""
        out = set()
        for cloid, order in sorted(self.executor.orders().items()):
            if not is_a_stop(order) or order["closed"]:
                continue
            try:
                seen = self.executor.order_status(cloid)
            except (ExecutionRefusal, TransportUnavailable):
                continue
            if seen["category"] == STATUS_LIVE:
                out.add(order["coin"])
        return sorted(out)

    def watch(self) -> dict:
        """UNE PASSE DE SURVEILLANCE, et elle tient deux choses.

        Le battement : périmé, il dit que le processus est mort, et la
        reprise commence armée. La protection : une position dont la
        protection n'est pas positivement établie AU-DELÀ D'UNE CADENCE
        finit en flat + BLOCK (§2quater.2.6) — on sort plutôt que de rester
        exposé sans stop.
        """
        now = self._now()
        if self.stale():
            self.arm(why="battement périmé — le processus n'a pas battu")

        since = self._since()
        naked = [c for c in self.executor.unprotected()
                 if c not in self.protections()]
        for coin in naked:
            since.setdefault(coin, now)
        for coin in list(since):
            if coin not in naked:
                since.pop(coin)
        overdue = sorted(coin for coin, first in since.items()
                         if now - float(first) > self.cadence_s)
        self._write_beat(now, since)

        report = {"armed": self.armed(), "unprotected": naked,
                  "overdue": overdue, "flattened": False}
        if overdue:
            report["flat_report"] = self.flatten(
                why=f"protection non établie au-delà d'une cadence : "
                    f"{overdue}")
            report["flattened"] = True
            report["armed"] = True
        return report
