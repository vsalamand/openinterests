"""L'EXÉCUTEUR HYPERLIQUID — la machine à états, le journal, la
réconciliation. Aucun réseau, aucune clé, aucune dépendance.

`docs/ROADMAP-V5.2.md` étape F : « Exécuteur HL : SDK, agent wallet,
machine à états TARGET→SUBMITTED→PARTIAL→FILLED→RECONCILED, réconciliateur
idempotent, kill switch ». Ce module est tout sauf le transport : c'est là
que vit la justesse, et c'est la partie qu'on peut prouver sans clé, sans
argent et sans exchange.

`BRIQUES.md` ligne 28 : « **Moteur d'ordres LIVE — N'EXISTE PAS** — jamais
construit (étape F jamais atteinte). Les simulateurs ci-dessus n'en
tiennent pas lieu. » C'est donc du neuf, et la règle de conservation est
respectée : rien de réutilisable n'existait.

LA SEULE ERREUR QUI COÛTE DE L'ARGENT RÉEL
-------------------------------------------
Croire plat ce qui ne l'est pas. Tout le reste se rattrape ; une position
oubliée sur un exchange, non. D'où la forme de ce module :

  - **l'INTENTION est écrite AVANT l'appel réseau.** C'est ce qui rend le
    redémarrage possible : un plantage entre l'envoi et l'accusé de
    réception laisse une intention sans réponse, que le rejeu relit comme
    `UNKNOWN` — pas comme « rien ne s'est passé ». L'ordre inverse
    (envoyer puis journaliser) perd exactement les ordres qu'on a le plus
    besoin de retrouver ;
  - **`UNKNOWN` est un état de PREMIÈRE CLASSE**, pas un code d'erreur. Il
    ne se résout que par réconciliation contre l'exchange, jamais par une
    hypothèse, jamais par expiration ;
  - **`UNKNOWN` BLOQUE.** Tant qu'un coin porte un ordre indéterminé,
    aucune nouvelle intention ne peut être écrite pour lui. Un exécuteur
    qui continue à travailler par-dessus une incertitude construit deux
    positions là où il en croit une.

L'IDEMPOTENCE EST DANS L'IDENTIFIANT, PAS DANS LA PRUDENCE
-----------------------------------------------------------
Chaque ordre porte un `cloid` DÉRIVÉ de façon déterministe de (candidat,
coin, frontière de barre, intention). Un réessai après timeout renvoie le
MÊME identifiant : c'est l'exchange qui déduplique, et la réconciliation
retrouve l'ordre par cet identifiant même si l'accusé de réception s'est
perdu. Un `cloid` aléatoire par tentative transformerait chaque timeout
réseau en doublon potentiel, et la prudence de l'appelant serait la seule
chose entre nous et une position double.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne signe rien, n'ouvre aucune socket et ne connaît aucune clé. Le
transport est injecté (`Exchange`), pour la même raison que la batterie du
crash-test prend son `measure` : ce qui doit être prouvé se prouve sur des
pannes provoquées, et une machine à états soudée à un vrai exchange est
une machine à états qu'on ne teste que quand il est trop tard.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

# --------------------------------------------------------------- états

INTENT = "INTENT"           # décidé et journalisé, RIEN n'est encore parti
SUBMITTED = "SUBMITTED"     # envoyé, accusé de réception reçu
PARTIAL = "PARTIAL"         # exécuté en partie
FILLED = "FILLED"           # exécuté en totalité
CANCELLED = "CANCELLED"     # annulé avant exécution complète
REJECTED = "REJECTED"       # refusé par l'exchange
UNKNOWN = "UNKNOWN"         # envoyé, issue INCONNUE — bloque tout
RECONCILED = "RECONCILED"   # notre vue == la vue de l'exchange. Terminal.

STATES = (INTENT, SUBMITTED, PARTIAL, FILLED, CANCELLED, REJECTED,
          UNKNOWN, RECONCILED)

#: Les transitions LÉGALES, et rien d'autre. Fail-closed : ce qui n'est pas
#: écrit ici est refusé, pas toléré.
#:
#: Deux asymétries voulues :
#:   - `UNKNOWN` est atteignable depuis TOUT état non terminal, parce que
#:     n'importe quel appel réseau peut ne pas répondre ;
#:   - `UNKNOWN` ne se quitte QUE par réconciliation. Il n'expire pas, il
#:     ne se « présume » pas résolu : la seule sortie est d'avoir demandé à
#:     l'exchange ce qu'il croit, lui.
TRANSITIONS = {
    INTENT: (SUBMITTED, REJECTED, UNKNOWN, CANCELLED),
    SUBMITTED: (PARTIAL, FILLED, CANCELLED, REJECTED, UNKNOWN),
    PARTIAL: (PARTIAL, FILLED, CANCELLED, UNKNOWN),
    FILLED: (RECONCILED, UNKNOWN),
    CANCELLED: (RECONCILED, UNKNOWN),
    REJECTED: (RECONCILED,),
    UNKNOWN: (PARTIAL, FILLED, CANCELLED, REJECTED, RECONCILED),
    RECONCILED: (),
}

#: Un ordre dans un de ces états n'attend plus rien de l'exchange.
TERMINAL = (RECONCILED,)

#: Un ordre dans un de ces états EMPÊCHE toute nouvelle intention sur le
#: même coin. `UNKNOWN` en fait partie, et c'est le cœur du module.
BLOCKING = (INTENT, SUBMITTED, PARTIAL, UNKNOWN)

#: Vocabulaire du journal. Fermé : un événement que le rejeu ignore est un
#: événement qui disparaît de l'état, et l'état décide d'engager du capital.
EVENTS = ("intent", "ack", "fill", "cancel", "reject", "unknown",
          "reconcile", "heartbeat", "kill_switch", "stop_placed",
          "stop_removed", "infra_fix", "ambiguous")


#: L'ÉTAT QU'UN ÉVÉNEMENT VISE. Une seule table, lue par l'écriture ET
#: par la relecture — elles ne peuvent donc plus diverger.
#:
#: `fill` est absent : sa cible dépend des quantités (PARTIAL ou FILLED),
#: elle se calcule et ne se déclare pas.
EVENT_TARGET = {"intent": INTENT, "ack": SUBMITTED, "cancel": CANCELLED,
                "reject": REJECTED, "unknown": UNKNOWN}


class ExecutorRefusal(Exception):
    """Refus plutôt qu'action sur un état incertain. Chaque site de levée
    est un chemin par lequel l'exécuteur agirait sans savoir où il en
    est — c'est-à-dire par lequel il perdrait de l'argent réel."""


# ---------------------------------------------------------- identifiants

def cloid(candidate: str, coin: str, boundary: int, intent: str) -> str:
    """L'identifiant client, DÉRIVÉ — jamais tiré au sort.

    Même (candidat, coin, frontière, intention) => même identifiant, donc
    un réessai après timeout est le MÊME ordre pour l'exchange, et la
    réconciliation le retrouve même quand l'accusé de réception s'est
    perdu. Un identifiant aléatoire par tentative ferait de chaque timeout
    réseau un doublon possible, et la seule protection serait que
    l'appelant pense à ne pas réessayer.

    Format Hyperliquid : 128 bits en hexadécimal préfixé.
    """
    raw = f"{candidate}|{coin}|{boundary}|{intent}".encode("utf-8")
    return "0x" + hashlib.sha256(raw).hexdigest()[:32]


# --------------------------------------------------------------- journal

class Journal:
    """Journal append-only des intentions, ordres, accusés, exécutions et
    réconciliations. Le fichier EST l'état ; rien n'est gardé en mémoire
    entre deux exécutions du processus.

    Une ligne ne se modifie jamais. Une correction est une ligne de plus,
    ce qui laisse voir ce qu'on croyait au moment où on le croyait — la
    seule chose qui permette, après coup, de comprendre une divergence.
    """

    def __init__(self, path):
        self.path = Path(path)

    def append(self, rec: dict) -> dict:
        ev = rec.get("event")
        if ev not in EVENTS:
            raise ExecutorRefusal(
                f"event inconnu {ev!r} — le rejeu l'ignorerait, donc l'état "
                f"reconstruit serait faux ({EVENTS})")
        rec.setdefault("t", int(time.time()))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False)
                     + "\n")
            fh.flush()
            # F3.5 — `flush()` VIDE LE TAMPON DE PYTHON, PAS CELUI DU
            # NOYAU. Sans `fsync`, une intention « écrite » avant l'appel
            # réseau peut encore n'exister nulle part sur le disque quand
            # la machine tombe : l'ordre part, la ligne disparaît, et le
            # redémarrage lit un journal qui ne sait rien d'un ordre peut-
            # être passé. Toute la garantie « l'intention précède le
            # réseau » repose sur cette ligne.
            os.fsync(fh.fileno())
        return rec

    def recover_truncated(self):
        """Met la dernière ligne tronquée en quarantaine et la rend.

        F3.3 — une ligne tronquée est le cas NORMAL d'un arrêt brutal, et
        `read()` levait sans offrir de suite : le journal devenait
        illisible, donc l'exécuteur inutilisable, exactement après le
        plantage qu'il est censé encaisser.

        La ligne n'est pas jetée : elle part dans un fichier `.truncated`
        à côté, horodaté. Elle décrit un ordre dont l'issue est inconnue —
        c'est précisément ce qu'il faut donner à la réconciliation, et
        jamais ce qu'il faut effacer.

        Rend `None` si rien n'était tronqué.
        """
        if not self.path.exists():
            return None
        raw = self.path.read_text(encoding="utf-8")
        lines = raw.splitlines(keepends=True)
        if not lines:
            return None
        last = lines[-1]
        try:
            json.loads(last)
            return None                      # rien de tronqué
        except ValueError:
            pass
        quarantine = self.path.with_suffix(
            f".truncated-{int(time.time())}.jsonl")
        quarantine.write_text(last, encoding="utf-8")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.writelines(lines[:-1])
            fh.flush()
            os.fsync(fh.fileno())
        return {"quarantined": str(quarantine), "line": last[:200],
                "next": ("réconcilier AVANT toute action : cette ligne "
                         "décrivait un ordre dont l'issue est inconnue")}

    def read(self) -> list:
        if not self.path.exists():
            return []
        out = []
        for n, ln in enumerate(
                self.path.read_text(encoding="utf-8").splitlines(), 1):
            if not ln.strip():
                continue
            try:
                out.append(json.loads(ln))
            except ValueError as e:
                # UNE LIGNE TRONQUÉE EST LE CAS NORMAL D'UN CRASH, pas une
                # anomalie exotique : le processus est mort en écrivant. La
                # sauter serait perdre précisément l'ordre dont on ignore
                # le sort. On refuse, et l'opérateur réconcilie.
                raise ExecutorRefusal(
                    f"{self.path}:{n} illisible ({e}) — probablement un "
                    "arrêt brutal pendant l'écriture. Cette ligne est "
                    "justement celle dont l'issue est inconnue : la sauter "
                    "reviendrait à déclarer plat un ordre peut-être passé. "
                    "Réconcilier contre l'exchange avant toute action")
        return out


# ----------------------------------------------------------- reconstruction

def target_state(event: str, rec: dict, current: "dict | None") -> "str | None":
    """L'état qu'une ligne fait atteindre — UNE seule implémentation.

    F6. La table `EVENT_TARGET` couvrait les cinq événements triviaux ;
    `fill` et `reconcile`, les deux seuls dont la cible se CALCULE, étaient
    recopiés à la main dans `replay()` et dans `_write()`. Le message de
    commit affirmait « declared ONCE and read by both » : c'était vrai de
    la partie facile et faux de la partie délicate, exactement aux deux
    endroits que le correctif prétendait unifier.

    Rend `None` pour un événement qui ne déplace aucun état.
    """
    if event == "fill":
        filled = (current or {}).get("filled_sz", 0) + rec.get("filled_sz", 0)
        total = rec.get("total_sz") or (current or {}).get("sz")
        return FILLED if (total is not None and filled >= total) else PARTIAL
    if event == "reconcile":
        return rec.get("state", RECONCILED)
    return EVENT_TARGET.get(event)


def ambiguous_coins(lines: list) -> set:
    """Coins dont la réponse de l'exchange n'est PAS interprétable.

    Toute la réconciliation retrouve les ordres par leur identifiant
    client. Si l'exchange rend un ordre VIVANT sans identifiant
    exploitable, l'ordre local n'est plus retrouvé — et il était alors
    résolu en « jamais abouti », donc terminal, donc position PLATE. Un
    ordre vivant devenait invisible, par le seul chemin qui reste après un
    plantage.

    L'ambiguïté est BORNÉE AU COIN, et elle se lève : une réponse
    redevenue lisible écrit `resolved: True`. Un garde qui ne se lève
    jamais est un exécuteur définitivement arrêté.
    """
    out = set()
    for ln in lines:
        if ln.get("event") != "ambiguous":
            continue
        coin = ln.get("coin")
        if not coin:
            continue
        out.discard(coin) if ln.get("resolved") else out.add(coin)
    return out


def net_position(orders: dict) -> dict:
    """{coin: position NETTE signée} — LA définition, et la seule.

    F1. L'appartenance avait été unifiée dans `holds_position`, mais le
    SIGNE vivait encore dans `position_book`, la DÉRIVE comparait ordre par
    ordre, et la PROTECTION regardait des ordres plutôt qu'une exposition.
    Trois lectures de « il y a une position », trois occasions de diverger.

    LE SIGNE VIENT DE `side`, ET DE LUI SEUL. `side` est ce qui part vers
    l'exchange : +1 achète, −1 vend. Une fermeture `reduce_only` d'un long
    est un `side = −1`, donc −taille, donc zéro net. L'ancien code
    inversait EN PLUS le signe quand `reduce_only`, ce qui faisait afficher
    +2× après une clôture complète — « croire qu'on tient » là où il n'y a
    plus rien, dans la fonction dont le commentaire revendiquait avoir
    corrigé cette famille.

    `UNKNOWN` gagne toujours : un coin portant le moindre ordre
    indéterminé est indéterminé, quelle que soit la netteté du reste.
    """
    book: dict = {}
    for o in orders.values():
        coin = o.get("coin")
        if not coin:
            continue
        if o["state"] == UNKNOWN:
            book[coin] = UNKNOWN
            continue
        if book.get(coin) == UNKNOWN:
            continue
        if holds_position(o):
            signed = o["filled_sz"] * (1 if o.get("side") == 1 else -1)
            cur = book.get(coin, 0)
            book[coin] = (cur if isinstance(cur, (int, float)) else 0) + signed
        else:
            book.setdefault(coin, 0)
    return book


def replay(lines: list) -> dict:
    """{cloid: ordre} — l'état de chaque ordre, reconstruit du journal SEUL.

    C'EST LE REDÉMARRAGE. Le processus peut mourir à n'importe quel point ;
    ce qui compte est que l'état d'après soit une FONCTION du fichier, pas
    un souvenir. Les transitions illégales lèvent : un journal qui décrit
    une trajectoire impossible décrit un état qui n'a jamais existé, et
    agir dessus serait pire que s'arrêter.

    Le cas qui justifie tout le reste : une `intent` sans `ack`, sans
    `reject` et sans `unknown` — le processus est mort entre le journal et
    le réseau. Elle reste `INTENT`, ce qui BLOQUE le coin. Elle ne devient
    jamais « rien ne s'est passé ».
    """
    orders: dict = {}
    for i, ln in enumerate(lines, 1):
        ev, cid = ln.get("event"), ln.get("cloid")
        if ev in ("heartbeat", "kill_switch", "infra_fix") or not cid:
            continue
        target = target_state(ev, ln, orders.get(cid))
        if ev == "reconcile":
            # LA TAILLE VIENT DE L'EXCHANGE, ET ELLE DOIT ENTRER DANS LE
            # LIVRE. Marquer un ordre FILLED sans reprendre la quantité
            # qu'il détient laissait `filled_sz` à zéro : le livre affichait
            # « rien » sur un coin où l'exchange porte une position, et
            # `unprotected()` ne la voyait pas non plus. Même famille que
            # le PARTIAL-puis-CANCELLED, découverte en corrigeant celui-là.
            if target == FILLED and ln.get("exchange_sz") is not None:
                o = orders.get(cid)
                if o is not None:
                    o["filled_sz"] = abs(float(ln["exchange_sz"]))
                    o["sz"] = o.get("sz") or o["filled_sz"]
        elif ev in ("stop_placed", "stop_removed"):
            o = orders.get(cid)
            if o is not None:
                o["stop"] = ev == "stop_placed"
            continue
        if target is None:
            continue
        cur = orders.get(cid)
        if cur is None:
            if target != INTENT:
                # UN ORDRE QUI APPARAÎT DÉJÀ ENVOYÉ n'a pas d'intention
                # journalisée : soit une ligne manque, soit quelqu'un a
                # court-circuité le journal. Dans les deux cas l'exécuteur
                # ne sait pas ce qu'il a fait.
                raise ExecutorRefusal(
                    f"journal ligne {i} : {cid} apparaît en {target} sans "
                    "intention journalisée. L'intention s'écrit AVANT "
                    "l'appel réseau ; sans elle on ne peut pas savoir ce "
                    "qui a été demandé")
            orders[cid] = {"cloid": cid, "state": INTENT,
                           "coin": ln.get("coin"), "side": ln.get("side"),
                           "sz": ln.get("sz"), "filled_sz": 0,
                           "boundary": ln.get("boundary"), "stop": False,
                           "reduce_only": bool(ln.get("reduce_only"))}
            continue
        if target != cur["state"] and target not in TRANSITIONS[cur["state"]]:
            raise ExecutorRefusal(
                f"journal ligne {i} : transition ILLÉGALE {cur['state']} -> "
                f"{target} pour {cid}. Depuis {cur['state']}, seules "
                f"{TRANSITIONS[cur['state']]} existent — un journal qui "
                "décrit une trajectoire impossible décrit un état qui n'a "
                "jamais existé")
        if ev == "fill":
            cur["filled_sz"] = cur.get("filled_sz", 0) + ln.get("filled_sz", 0)
            if ln.get("total_sz"):
                cur["sz"] = ln["total_sz"]
        cur["state"] = target
    return orders


def holds_position(order: dict) -> bool:
    """Cet ordre laisse-t-il une position OUVERTE chez l'exchange ?

    UNE SEULE DÉFINITION, consultée par les deux garde-fous. Le gate QA a
    trouvé l'oubli DUPLIQUÉ dans `position_book` et `unprotected`, et l'a
    dit : corriger l'un sans l'autre laisse le risque entier.

    `CANCELLED` compte dès qu'il porte du fill. `PARTIAL -> CANCELLED` est
    une transition légale et un cas réel — exécution partielle, puis
    annulation du reste — et le solde exécuté existe CHEZ L'EXCHANGE. Le
    traiter comme une non-position le rendait invisible aux deux gardes à
    la fois : livre à zéro, et jamais signalé « sans stop ». C'est
    exactement « croire plat ce qui ne l'est pas ».
    """
    return (order.get("state") in (FILLED, PARTIAL, CANCELLED, RECONCILED)
            and bool(order.get("filled_sz")))


def position_book(orders: dict) -> dict:
    """Alias historique de `net_position`. Une seule implémentation."""
    return net_position(orders)


def blocked_coins(orders: dict) -> list:
    """Les coins sur lesquels aucune intention nouvelle n'est permise."""
    return sorted({o["coin"] for o in orders.values()
                   if o["state"] in BLOCKING and o.get("coin")})


def unknown_orders(orders: dict) -> list:
    return sorted(c for c, o in orders.items() if o["state"] == UNKNOWN)


# ------------------------------------------------------------- l'exchange

class Exchange:
    """Le transport, INJECTÉ. Interface minimale et suffisante.

    Injecté plutôt que codé ici, pour la raison qui vaut aussi pour la
    batterie du crash-test : ce qui doit être prouvé — reprise après
    plantage, doublon, exécution partielle, désynchronisation — se prouve
    sur des pannes PROVOQUÉES. Une machine à états soudée à un vrai
    exchange n'est testée que le jour où il est trop tard.
    """

    def place(self, order: dict) -> dict:
        raise NotImplementedError

    def cancel(self, cloid: str) -> dict:
        raise NotImplementedError

    def open_orders(self) -> list:
        raise NotImplementedError

    def positions(self) -> list:
        raise NotImplementedError

    def fills(self, since: int) -> list:
        raise NotImplementedError


# ------------------------------------------------------------- l'exécuteur

class Executor:
    """La machine à états, au-dessus du journal et d'un transport.

    Invariants tenus par le code, pas par l'appelant :

      1. rien ne part sur le réseau avant que l'intention soit journalisée
         ET écrite sur disque ;
      2. aucune action nouvelle tant qu'un ordre indéterminé traîne — la
         réconciliation d'abord ;
      3. la réconciliation est idempotente : la relancer deux fois donne le
         même état, parce qu'elle compare par identifiant client et écrit
         des lignes, jamais des deltas ;
      4. le coupe-circuit interdit toute NOUVELLE exposition, jamais la
         sortie d'une position existante — un coupe-circuit qui empêche de
         se mettre à plat est un piège, pas une sécurité.
    """

    def __init__(self, journal: Journal, exchange: Exchange, *,
                 candidate: str, heartbeat_max_s: int = 900):
        self.j = journal
        self.x = exchange
        self.candidate = candidate
        self.heartbeat_max_s = heartbeat_max_s

    # -- LA SEULE PORTE PAR LAQUELLE UN ÉVÉNEMENT D'ORDRE S'ÉCRIT -------

    def _write(self, rec: dict, orders: "dict | None" = None) -> dict:
        """Journalise APRÈS avoir vérifié que la transition est légale.

        L'INVARIANT QUI MANQUAIT, ET IL MANQUAIT PARTOUT. « Toute écriture
        au journal est une transition légale depuis l'état courant » était
        vérifié à la RELECTURE et jamais à l'ÉCRITURE. Le journal pouvait
        donc accepter une ligne que `replay()` refuserait ensuite — le
        fichier devenait irrejouable, en silence, et la casse n'apparaissait
        qu'au redémarrage suivant, c'est-à-dire au pire moment.

        Le recensement a donné **18 écritures illégales possibles** sur
        5 événements × 6 états vivants, dont 6 atteignables par le simple
        renvoi d'un ordre non terminal. Le gate QA en avait trouvé une ;
        les corriger une par une aurait laissé les dix-sept autres.

        Une seule porte, donc, et le refus tombe AVANT que l'octet parte.
        """
        ev, cid = rec.get("event"), rec.get("cloid")
        if ev in ("heartbeat", "kill_switch", "infra_fix") or not cid:
            return self.j.append(rec)
        orders = self.state() if orders is None else orders
        cur = orders.get(cid)
        # LA CIBLE SE DEMANDE, ELLE NE SE RECALCULE PAS. Cette porte
        # gardait sa PROPRE copie du calcul de `fill` et de `reconcile` —
        # les deux seules cibles qui se calculent, c'est-à-dire exactement
        # les deux que `target_state` existait pour unifier. Les deux
        # copies étaient d'accord, et l'auraient été jusqu'à ce que l'une
        # bouge : c'est la définition d'un invariant annoncé et non tenu.
        # `stop_placed`/`stop_removed` ne visent aucun état : `target_state`
        # rend `None`, et le `None` ci-dessous les journalise tels quels.
        target = target_state(ev, rec, cur)
        if target is None:
            return self.j.append(rec)
        if cur is None:
            if target != INTENT:
                raise ExecutorRefusal(
                    f"{cid} : écriture {ev!r} sans intention journalisée — "
                    "l'intention s'écrit AVANT l'appel réseau")
        elif target != cur["state"] and target not in TRANSITIONS[
                cur["state"]]:
            raise ExecutorRefusal(
                f"{cid} : écriture REFUSÉE — {ev!r} viserait "
                f"{cur['state']} -> {target}, qui n'est pas une transition "
                f"légale (§2 : depuis {cur['state']}, seules "
                f"{TRANSITIONS[cur['state']]}). Écrire cette ligne rendrait "
                "le journal irrejouable ; refuser est le seul comportement "
                "sûr")
        return self.j.append(rec)

    # -- lecture d'état -------------------------------------------------
    def state(self) -> dict:
        return replay(self.j.read())

    def ambiguous_coins(self) -> set:
        """Les coins dont la réponse de l'exchange n'est pas lisible."""
        return ambiguous_coins(self.j.read())

    def net_positions(self) -> dict:
        """L'exposition nette par coin, INDÉTERMINÉE là où la réponse de
        l'exchange ne l'est pas. Une exposition qu'on ne sait pas mesurer
        n'est jamais représentée par zéro."""
        book = net_position(self.state())
        for coin in self.ambiguous_coins():
            book[coin] = UNKNOWN
        return book

    def killed(self) -> bool:
        """Le coupe-circuit est-il armé ? Dernière ligne qui en parle."""
        armed = False
        for ln in self.j.read():
            if ln.get("event") == "kill_switch":
                armed = bool(ln.get("armed"))
        return armed

    def arm_kill_switch(self, why: str) -> None:
        self._write({"event": "kill_switch", "armed": True, "why": why,
                       "candidate": self.candidate})

    def disarm_kill_switch(self, why: str) -> None:
        self._write({"event": "kill_switch", "armed": False, "why": why,
                       "candidate": self.candidate})

    # -- le heartbeat et son fail-safe ----------------------------------
    def beat(self) -> None:
        self._write({"event": "heartbeat", "candidate": self.candidate})

    def heartbeat_age(self, now: "int | None" = None) -> "int | None":
        now = now if now is not None else int(time.time())
        last = max((ln["t"] for ln in self.j.read()
                    if ln.get("event") == "heartbeat"), default=None)
        return None if last is None else now - last

    def check_heartbeat(self, now: "int | None" = None) -> dict:
        """Un exécuteur muet est un exécuteur dont personne ne sait s'il
        tient une position. Passé le délai, le coupe-circuit s'arme TOUT
        SEUL : la sécurité qui exige qu'un humain la déclenche est une
        sécurité qui n'agit pas la nuit.

        Un heartbeat ABSENT (aucun encore écrit) n'est pas « frais ». Il
        est inconnu, donc traité comme périmé — même règle que partout
        ailleurs ici.
        """
        age = self.heartbeat_age(now)
        stale = age is None or age > self.heartbeat_max_s
        if stale and not self.killed():
            self.arm_kill_switch(
                f"heartbeat périmé (âge={age}s > {self.heartbeat_max_s}s) — "
                "un exécuteur muet peut tenir une position que personne ne "
                "surveille ; aucune nouvelle exposition tant que ce n'est "
                "pas expliqué"
                if age is not None else
                "aucun heartbeat journalisé — absent n'est pas frais")
        return {"age_s": age, "stale": stale, "max_s": self.heartbeat_max_s}

    # -- le chemin d'un ordre -------------------------------------------
    def submit(self, *, coin: str, side: int, sz: float, boundary: int,
               intent: str = "open", reduce_only: bool = False,
               px: "float | None" = None) -> dict:
        """Journalise l'intention, PUIS envoie. Jamais l'inverse.

        Les refus, dans l'ordre où ils comptent : coupe-circuit armé
        (aucune exposition nouvelle), coin bloqué (un ordre en vol ou
        indéterminé), ordre déjà connu (l'identifiant est déterministe,
        donc un doublon se voit avant de partir).
        """
        cid = cloid(self.candidate, coin, boundary, intent)
        orders = self.state()
        if self.killed() and not reduce_only:
            raise ExecutorRefusal(
                "coupe-circuit ARMÉ — aucune exposition nouvelle. Une "
                "sortie (reduce_only) reste permise : un coupe-circuit qui "
                "empêche de se mettre à plat est un piège")
        existing = orders.get(cid)
        if existing is not None:
            if existing["state"] in TERMINAL:
                raise ExecutorRefusal(
                    f"{cid} est déjà terminé ({existing['state']}) — le "
                    "renvoyer serait un second ordre sous une identité qui "
                    "en désigne un premier")
            # AUCUN RENVOI SANS RÉCONCILIATION PRÉALABLE.
            #
            # Le renvoi depuis SUBMITTED reposait sur une propriété NON
            # DÉMONTRÉE : que l'exchange déduplique deux ordres portant le
            # même `cloid`. Si ce n'est pas le cas, un ordre déjà accepté
            # est envoyé une seconde fois — un double ordre, avec du
            # capital réel en face. Un exécuteur ne s'appuie pas sur une
            # propriété d'exchange qu'il n'a pas vérifiée.
            #
            # Le `cloid` dérivé garde toute sa valeur : il retrouve l'ordre
            # à la réconciliation même quand l'accusé s'est perdu, et il
            # déduplique SI l'exchange le fait. On n'en DÉPEND simplement
            # plus.
            #
            # Le coût est un aller-retour de réconciliation, qui rend une
            # information vraie. Le prix de l'autre choix était un ordre
            # que personne n'a voulu.
            raise ExecutorRefusal(
                f"{cid} existe déjà en {existing['state']} — aucun renvoi "
                "n'est permis sans réconciliation préalable. L'état doit "
                "venir de l'exchange, jamais d'une supposition sur sa "
                "déduplication")
        if coin in ambiguous_coins(self.j.read()) and not reduce_only:
            raise ExecutorRefusal(
                f"{coin} est INDÉTERMINÉ : l'exchange rend un ordre vivant "
                "sans identifiant exploitable, donc son exposition n'est "
                "pas mesurable. Aucune exposition nouvelle tant que la "
                "réponse n'est pas lisible — une taille qu'on ne sait pas "
                "lire ne se dimensionne pas")
        if reduce_only:
            # UNE MISE À PLAT N'EST PAS UNE EXPOSITION NOUVELLE. Le blocage
            # du coin protège contre l'ouverture par-dessus une
            # incertitude ; l'appliquer à une SORTIE enfermerait une
            # position partiellement exécutée sans aucun moyen de la
            # solder. Un garde qui empêche de se mettre à plat est un
            # piège, pas une sécurité — même raison que pour le
            # coupe-circuit.
            pass
        elif coin in blocked_coins(orders):
            raise ExecutorRefusal(
                f"{coin} porte déjà un ordre en vol ou INDÉTERMINÉ "
                f"({[o['state'] for o in orders.values() if o.get('coin') == coin]}) "
                "— réconcilier d'abord. Travailler par-dessus une "
                "incertitude construit deux positions là où on en croit une")
        rec = self._write({
            "event": "intent", "cloid": cid, "coin": coin, "side": side,
            "sz": sz, "boundary": boundary, "intent": intent,
            "reduce_only": reduce_only, "candidate": self.candidate})
        return self._send({"cloid": cid, "coin": coin, "side": side,
                           "sz": sz, "state": INTENT, "filled_sz": 0,
                           "reduce_only": reduce_only,
                           "boundary": boundary}, px, rec)

    def _send(self, order: dict, px, _intent_rec=None) -> dict:
        try:
            ack = self.x.place({"cloid": order["cloid"], "coin": order["coin"],
                                "side": order["side"], "sz": order["sz"],
                                "px": px,
                                "reduce_only": order.get("reduce_only",
                                                         False)})
        except Exception as e:
            # L'ÉCHEC RÉSEAU NE DIT RIEN SUR L'ORDRE. Il peut être arrivé,
            # avoir été accepté, et la réponse s'être perdue. C'est le cas
            # exact pour lequel UNKNOWN existe.
            self._write({"event": "unknown", "cloid": order["cloid"],
                           "coin": order["coin"],
                           "why": f"envoi sans réponse : {type(e).__name__} "
                                  f"{str(e)[:120]}",
                           "candidate": self.candidate})
            raise ExecutorRefusal(
                f"{order['cloid']} : envoi sans réponse — état INDÉTERMINÉ, "
                "réconcilier avant toute action sur ce coin") from e
        if ack.get("status") == "rejected":
            self._write({"event": "reject", "cloid": order["cloid"],
                           "coin": order["coin"],
                           "why": str(ack.get("why"))[:200],
                           "candidate": self.candidate})
            return {"state": REJECTED, "cloid": order["cloid"], "ack": ack}
        self._write({"event": "ack", "cloid": order["cloid"],
                       "coin": order["coin"], "oid": ack.get("oid"),
                       "candidate": self.candidate})
        return {"state": SUBMITTED, "cloid": order["cloid"], "ack": ack}

    def record_fill(self, cid: str, coin: str, filled_sz: float,
                    total_sz: float) -> dict:
        """Une exécution, partielle ou totale. Les tailles s'ACCUMULENT :
        trois exécutions partielles de 1/3 font un ordre plein, et c'est
        le journal qui l'établit, pas un drapeau que quelqu'un met à jour."""
        return self._write({"event": "fill", "cloid": cid, "coin": coin,
                              "filled_sz": filled_sz, "total_sz": total_sz,
                              "candidate": self.candidate})

    # -- la réconciliation ----------------------------------------------
    def reconcile(self) -> dict:
        """Comparer notre vue à celle de l'exchange, et écrire l'écart.

        IDEMPOTENTE : elle compare par identifiant client et journalise un
        état, jamais un delta. La relancer deux fois donne le même
        résultat — ce qui est indispensable, parce qu'elle tourne
        précisément quand on ne sait plus combien de fois quelque chose a
        eu lieu.

        C'est la SEULE sortie de `UNKNOWN`. Un ordre indéterminé ne se
        résout pas par expiration ni par supposition : on demande à
        l'exchange ce qu'il croit, et on écrit sa réponse.
        """
        orders = self.state()
        try:
            rows = list(self.x.open_orders())
            # Les lignes SANS identifiant sont écartées de l'index : les y
            # laisser les agrégerait toutes sous la clé `None`, où elles
            # se masqueraient l'une l'autre. Elles sont jugées ci-dessous,
            # sur CETTE réponse — pas sur une seconde, qui pourrait ne pas
            # dire la même chose.
            open_orders = {o["cloid"]: o for o in rows if o.get("cloid")}
            positions = {p.get("coin"): p for p in self.x.positions()}
        except Exception as e:
            raise ExecutorRefusal(
                f"réconciliation impossible ({type(e).__name__}) — l'état "
                "reste INDÉTERMINÉ. Ne rien faire est le comportement "
                "correct : agir sans savoir est la seule erreur qui coûte "
                "du capital") from e
        # UNE RÉPONSE AMBIGUË SE TRAITE AVANT TOUT LE RESTE. Un ordre
        # vivant sans identifiant exploitable rend le COIN entier
        # indéterminé : sans identifiant, rien ne dit à quel ordre local il
        # correspond, donc rien n'autorise à déclarer disparu ce qui ne
        # l'est pas.
        ambiguous = {r.get("coin") for r in rows
                     if not r.get("cloid") and r.get("coin")}
        known = ambiguous_coins(self.j.read())
        for coin in sorted(ambiguous - known):
            self.j.append({"event": "ambiguous", "coin": coin, "t": None,
                           "candidate": self.candidate,
                           "why": ("l'exchange rend un ordre VIVANT sans "
                                   "identifiant exploitable : l'exposition "
                                   "de ce coin n'est pas mesurable")})
        for coin in sorted(known - ambiguous):
            self.j.append({"event": "ambiguous", "coin": coin, "t": None,
                           "resolved": True, "candidate": self.candidate,
                           "why": "réponse redevenue lisible"})
        ambiguous |= (known & ambiguous)

        resolved, drift = [], []
        for cid, o in sorted(orders.items()):
            if o["state"] in TERMINAL:
                continue
            if o.get("coin") in ambiguous:
                # Aucun ordre de ce coin ne devient terminal.
                continue
            live = open_orders.get(cid)
            if live is not None:
                continue                      # toujours en vol, rien à dire
            pos = positions.get(o["coin"])
            held = float(pos.get("sz", 0)) if pos else 0.0
            # LE CHEMIN DE SECOURS NE DOIT PAS CASSER CE QU'IL RÉPARE.
            # Cette boucle écrivait `RECONCILED` quel que soit l'état de
            # départ. Or `RECONCILED` n'est légal ni depuis INTENT, ni
            # depuis SUBMITTED, ni depuis PARTIAL : `reconcile()` — appelé
            # précisément après un plantage entre le journal et le réseau —
            # écrivait une ligne que `replay()` refuserait au redémarrage
            # suivant. La récupération corrompait le journal, en silence,
            # et la casse n'apparaissait qu'au prochain `state()`.
            #
            # On passe donc par l'état que l'EXCHANGE établit, puis par
            # RECONCILED — deux lignes, deux transitions légales.
            for state in self._reconcile_path(o["state"], held):
                self._write({"event": "reconcile", "cloid": cid,
                               "coin": o["coin"], "state": state,
                               "exchange_sz": held,
                               "why": ("levée d'INDÉTERMINÉ par l'exchange"
                                       if o["state"] == UNKNOWN else
                                       "état établi par l'exchange"),
                               "candidate": self.candidate})
            if o["state"] == UNKNOWN:
                resolved.append(cid)
        # F1.3 — LA DÉRIVE SE MESURE SUR LE NET PAR COIN, une seule fois,
        # après réconciliation. Comparer ordre par ordre criait au
        # désaccord dès qu'une position était portée par deux ordres, et
        # taisait un désaccord réel quand l'ordre qui la portait sortait
        # de la liste regardée. Une exposition se compare à une exposition.
        for coin, ours in sorted(net_position(self.state()).items()):
            if ours == UNKNOWN or coin in ambiguous:
                continue
            pos = positions.get(coin)
            theirs = (float(pos.get("sz", 0))
                      * (1 if pos.get("side", 1) > 0 else -1)) if pos else 0.0
            if abs(float(ours) - theirs) > 1e-9:
                drift.append({"coin": coin, "ours": float(ours),
                              "exchange": theirs})
        if drift:
            # DÉSYNCHRONISATION : notre livre et celui de l'exchange ne
            # disent pas la même chose. Le coupe-circuit s'arme, parce que
            # continuer à dimensionner sur un livre faux est la manière la
            # plus directe de dépasser la perte maximale déclarée.
            self.arm_kill_switch(
                "désynchronisation avec l'exchange : "
                + json.dumps(drift, sort_keys=True))
        self.beat()
        return {"resolved": resolved, "drift": drift,
                "orders": len(orders),
                "ambiguous_coins": sorted(ambiguous),
                "unknown_remaining": unknown_orders(self.state())}

    @staticmethod
    def _reconcile_path(state: str, held: float) -> list:
        """Le chemin LÉGAL de `state` vers son état final, vu ce que porte
        l'exchange. Chaque arc est vérifié contre `TRANSITIONS` : un chemin
        qui n'existe pas fait lever ICI, plutôt que de laisser une ligne
        illégale dans le journal.

        LE DÉFAUT ÉTAIT PLUS LARGE QUE SON CONSTAT. Le gate a vu que
        `reconcile()` écrivait `RECONCILED` depuis INTENT/SUBMITTED/PARTIAL,
        trois transitions illégales. En le corrigeant, un second chemin est
        apparu : l'ancien code résolvait un INDÉTERMINÉ en `CANCELLED` et
        s'arrêtait là, ce qui laissait `submit()` le renvoyer — et l'accusé
        de réception écrivait alors `CANCELLED -> SUBMITTED`, illégal
        aussi. Les tests ne le voyaient pas parce qu'aucun ne rappelait
        `replay()` après la reprise.

        D'où la règle, plus stricte et plus sûre : une réconciliation qui
        ÉTABLIT avec l'exchange qu'un ordre n'a jamais abouti le rend
        TERMINAL. Pas de reprise à cette frontière de barre — la stratégie
        ré-émettra à la suivante. Le coût est une entrée manquée ; le prix
        de l'autre choix est un double envoi.

        `INTENT` + position détenue s'arrête à `UNKNOWN` : un ordre dont on
        n'a jamais eu l'accusé de réception ne se déclare pas exécuté sur
        la seule présence d'une position, qui peut venir d'ailleurs. Ne pas
        savoir se journalise ; se tromper coûte.
        """
        if state in TERMINAL:
            path = []
        elif state in (FILLED, CANCELLED, REJECTED):
            path = [RECONCILED]
        elif state == INTENT and held:
            path = [UNKNOWN]
        elif held:
            path = [FILLED, RECONCILED]
        else:
            path = [CANCELLED, RECONCILED]
        prev = state
        for step in path:
            if step not in TRANSITIONS[prev]:
                raise ExecutorRefusal(
                    f"réconciliation impossible : {prev} -> {step} n'est "
                    "pas une transition légale (§2). Écrire cette ligne "
                    "rendrait le journal irrejouable — ne rien écrire et "
                    "escalader est le seul comportement sûr")
            prev = step
        return path

    # -- annulation et mise à plat (F2.5, F3.1, F3.2) --------------------

    def cancel(self, cid: str, coin: str) -> dict:
        """Annule un ordre à l'exchange, puis journalise.

        F2.5 — il n'existait AUCUN chemin d'annulation : rien ne pouvait
        retirer un ordre en vol, et un `UNKNOWN` que l'exchange montrait
        encore ouvert n'avait aucune issue (F3.1). L'annulation est cette
        issue : `UNKNOWN -> CANCELLED` est une transition légale, et elle
        vient d'un fait constaté chez l'exchange, pas d'une supposition.

        L'ordre des opérations est le même que pour un envoi : l'exchange
        d'abord, le journal ensuite. Une annulation qui échoue ne doit pas
        laisser une ligne disant qu'elle a réussi.
        """
        self.x.cancel(cid)
        return self._write({"event": "cancel", "cloid": cid, "coin": coin,
                            "candidate": self.candidate})

    def flatten(self, coin: str, boundary: int) -> dict:
        """Met un coin à plat, quelle que soit l'exposition qui reste.

        F3.2 — `submit` refuse tout ordre existant, ce qui rendait une
        position PARTIELLEMENT exécutée impossible à solder : le coin était
        bloqué, et le seul chemin restant aurait été de ne rien faire. Une
        mise à plat n'est pas une exposition nouvelle ; elle est toujours
        permise, coupe-circuit armé compris.
        """
        net = net_position(self.state()).get(coin, 0)
        if net == UNKNOWN:
            raise ExecutorRefusal(
                f"{coin} est INDÉTERMINÉ — réconcilier avant de solder : "
                "on ne met pas à plat une position dont on ignore la taille")
        if not isinstance(net, (int, float)) or abs(net) <= 1e-12:
            return {"state": "déjà plat", "coin": coin, "net": net}
        return self.submit(coin=coin, side=-1 if net > 0 else 1,
                           sz=abs(net), boundary=boundary,
                           intent="flatten", reduce_only=True)

    # -- les stops côté exchange ----------------------------------------

    def place_stop(self, cid: str, coin: str, trigger_px: float) -> dict:
        """Le stop vit CHEZ L'EXCHANGE, pas dans ce processus.

        Un stop tenu côté client disparaît avec le processus : c'est
        exactement au moment où l'exécuteur tombe qu'on en a besoin.

        F2.2 — IL FERME, DONC IL PREND LE SENS INVERSE DE LA POSITION. Le
        sens était laissé au défaut du transport ; un stop de position
        SHORT partait alors du mauvais côté et aurait doublé la position au
        lieu de la solder.

        F2.3 — IL N'EST JOURNALISÉ QUE S'IL EST ACCEPTÉ. L'accusé n'était
        pas vérifié : un stop REFUSÉ — marge, prix hors bornes — était
        enregistré comme placé, et `unprotected()` ne signalait donc jamais
        cette position. Une protection fantôme est pire qu'aucune : elle
        éteint l'alerte.
        """
        net = net_position(self.state()).get(coin, 0)
        if net == UNKNOWN or not isinstance(net, (int, float)) or not net:
            raise ExecutorRefusal(
                f"aucune position nette connue sur {coin} — un stop protège "
                "une exposition, il ne s'en invente pas une")
        ack = self.x.place({"cloid": cid + "s", "coin": coin,
                            "side": -1 if net > 0 else 1, "sz": abs(net),
                            "trigger_px": trigger_px, "reduce_only": True,
                            "kind": "stop"})
        if str(ack.get("status")) != "ok":
            raise ExecutorRefusal(
                f"stop REFUSÉ sur {coin} ({ack.get('why')}) — rien n'est "
                "journalisé : une protection fantôme éteint l'alerte que "
                "`unprotected()` doit donner")
        return self._write({"event": "stop_placed", "cloid": cid,
                            "coin": coin, "trigger_px": trigger_px,
                            "oid": ack.get("oid"),
                            "candidate": self.candidate})

    def unprotected(self) -> list:
        """Coins dont l'exposition NETTE n'est pas nulle et qu'aucun stop
        ne protège.

        F1.4 — la version précédente parcourait les ORDRES. Un long ouvert
        SANS stop puis intégralement soldé restait signalé « à protéger »
        alors que le net était zéro ; et l'exclusion `reduce_only` cachait
        au contraire l'exposition qu'une fermeture partielle laissait
        derrière. Une exposition se lit sur le net, jamais ordre par ordre.
        """
        orders = self.state()
        protected = {o["coin"] for o in orders.values() if o.get("stop")}
        return sorted(c for c, n in self.net_positions().items()
                      if n == UNKNOWN or (isinstance(n, (int, float))
                                          and abs(n) > 1e-12
                                          and c not in protected))
