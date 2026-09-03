"""LE NOYAU D'EXÉCUTION — le journal, les phases, l'exposition, la
réconciliation. Aucun réseau, aucune clé, aucune dépendance.

`ROADMAP-V5.2.md` étape F : « Exécuteur HL : SDK, agent wallet, machine à
états TARGET→SUBMITTED→PARTIAL→FILLED→RECONCILED, réconciliateur idempotent,
kill switch ». Ce module est tout sauf le transport et le coupe-circuit :
c'est là que vit la justesse, et c'est la partie qu'on peut prouver sans
clé, sans argent et sans exchange.

`BRIQUES.md` ligne 28 : « **Moteur d'ordres LIVE — N'EXISTE PAS** ». La
règle de conservation est respectée : `cards/journal.py` et
`machine/appendonly.py` ont été relus avant d'écrire une ligne — aucun des
deux n'écrit durablement (ni `fsync`, ni remplacement atomique) et le
premier SAUTE en silence une ligne tronquée, ce qui est exactement la
propriété 1 à l'envers.

LA SEULE ERREUR QUI COÛTE DE L'ARGENT RÉEL
-------------------------------------------
Croire plat ce qui ne l'est pas. Tout le reste se rattrape ; une position
oubliée sur un exchange, non.

CINQ PHASES, ET AUCUNE TABLE D'ARCS
------------------------------------
La spécification gelée nomme cinq phases et les ordonne. Une phase ne
recule jamais : chaque événement porte la phase AU MOINS à ce qu'il
établit, et l'ordre total suffit. Un graphe d'arcs, lui, n'a aucune source
normative — le déclarer reviendrait à écrire un oracle qu'on ne pourrait
tester que contre lui-même, ce que la livraison précédente a payé quatre
fois.

Ce qui n'est pas une phase ne s'y déguise pas :

  - **l'incertitude** est une CONDITION orthogonale. Elle porte sur un
    ordre ou sur un coin entier, elle n'est jamais terminale, et elle ne
    vaut JAMAIS « plat ». Elle ne se lève que par une lecture de
    l'exchange ;
  - **le refus** et **l'annulation** sont des FAITS d'exchange
    journalisés. Ils ferment un ordre là où il en était, sans lui inventer
    d'étape.

DEUX CANAUX, ET LA FRONTIÈRE EST NETTE
---------------------------------------
Un fait de l'exchange se RETOURNE : accepté comme refusé, l'appelant décide
de la suite. Une raison de ne pas continuer LÈVE : l'issue inconnue, le
coin indéterminé, l'ordre déjà connu. La livraison précédente confondait
les deux, et un refus métier déterministe sortait par la même porte qu'une
coupure réseau.

LES EXÉCUTIONS NE VIENNENT QUE DE L'EXCHANGE
---------------------------------------------
Aucune méthode publique ne permet de déclarer un fill. Ils entrent par la
réponse d'envoi ou par la réconciliation. Il n'existe donc aucun chemin par
lequel un appelant peut inventer une position.

CE QUE CE MODULE NE FAIT PAS, ET C'EST DÉLIBÉRÉ
------------------------------------------------
Ni coupe-circuit, ni surveillance, ni porte pré-live, ni sonde testnet.
Cette livraison est un noyau d'exécution vérifié, pas un exécuteur terminé
— et les deux ne se ressemblent que de loin.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

# ------------------------------------------------------------- les phases

TARGET = "TARGET"            # décidé et journalisé, RIEN n'est encore parti
SUBMITTED = "SUBMITTED"      # l'exchange a accusé réception
PARTIAL = "PARTIAL"          # exécuté en partie
FILLED = "FILLED"            # exécuté en totalité
RECONCILED = "RECONCILED"    # notre vue == celle de l'exchange. Terminal.

PHASES = (TARGET, SUBMITTED, PARTIAL, FILLED, RECONCILED)
_RANK = {p: i for i, p in enumerate(PHASES)}

#: Un ordre dans une de ces phases peut encore bouger CHEZ L'EXCHANGE.
_IN_FLIGHT = (TARGET, SUBMITTED, PARTIAL)

#: Vocabulaire du journal, fermé AUX DEUX BOUTS. Un événement que la
#: relecture ignorerait disparaîtrait de l'état, et l'état décide d'engager
#: du capital : il est donc refusé à l'écriture ET à la relecture.
EVENTS = ("target", "ack", "fill", "closed", "undetermined", "reconciled",
          "stop")

#: Les trois issues d'un verbe d'exchange, et rien d'autre. Ce qui n'est pas
#: reconnu vaut « inconnu » : la lecture prudente est la seule sûre.
ACCEPTED, REJECTED, UNKNOWN = "accepted", "rejected", "unknown"

_EPS = 1e-12


class ExecutionRefusal(Exception):
    """Refus d'agir plutôt qu'action sur un état incertain.

    `outcome` porte l'issue d'exchange quand le refus vient d'elle
    (`unknown`, `rejected`) et vaut `None` quand il vient de nous. Un
    appelant doit pouvoir savoir laquelle sans lire un message : du texte
    n'est pas un contrat.
    """

    def __init__(self, message, outcome=None):
        super().__init__(message)
        self.outcome = outcome


class TransportUnavailable(Exception):
    """Le contrôle n'a PAS PU s'exécuter : clé absente, bibliothèque
    absente, réseau non déclaré, compte inconnu.

    Ce n'est aucune des trois issues. Le ranger dans l'une d'elles rendrait
    un verdict sur une question jamais posée — le « vert par absence » qui
    a coûté la livraison précédente, où un contrôle de retrait rapportait
    « refusé » sans avoir appelé l'exchange.
    """


class _Undetermined:
    """L'exposition qu'on ne sait pas mesurer.

    Elle n'est pas `0`, et surtout elle REFUSE de se comporter comme un
    nombre : additionner, comparer, ou simplement tester `if net:` sur une
    exposition inconnue est un bug, et un bug silencieux est celui qui
    coûte. Ici il lève.
    """

    __slots__ = ()

    def __repr__(self):
        return "UNDETERMINED"

    def _refuse(self, *_a):
        raise ExecutionRefusal(
            "exposition INDÉTERMINÉE — elle ne s'additionne pas, ne se "
            "compare pas et ne se teste pas : réconcilier d'abord. Une "
            "taille qu'on ne sait pas lire ne se dimensionne pas")

    __add__ = __radd__ = __sub__ = __rsub__ = _refuse
    __mul__ = __rmul__ = __neg__ = __abs__ = _refuse
    __float__ = __int__ = __bool__ = _refuse
    __lt__ = __le__ = __gt__ = __ge__ = _refuse


UNDETERMINED = _Undetermined()


# ---------------------------------------------------------- l'identifiant

def client_id(candidate: str, coin: str, boundary: int, intent: str) -> str:
    """L'identifiant client, DÉRIVÉ — jamais tiré au sort.

    Même (candidat, coin, frontière, intention) => même identifiant. Un
    identifiant aléatoire par tentative ferait de chaque panne réseau un
    doublon possible, et la seule protection serait que l'appelant pense à
    ne pas réessayer.

    On ne dépend PAS de la déduplication d'Hyperliquid, qui n'a jamais été
    vérifiée : le renvoi est fermé par le journal. L'identifiant sert à
    RETROUVER l'ordre quand l'accusé s'est perdu.

    Format Hyperliquid : 128 bits en hexadécimal préfixé.
    """
    raw = f"{candidate}|{coin}|{boundary}|{intent}".encode("utf-8")
    return "0x" + hashlib.sha256(raw).hexdigest()[:32]


# --------------------------------------------------- l'écriture durable

def sync_directory(directory) -> None:
    """Rendre durable l'ENTRÉE de répertoire, pas seulement le fichier.

    `fsync` sur un descripteur de fichier rend durables les données et
    l'inode ; il ne dit RIEN de l'entrée qui référence un fichier neuf. Un
    plantage juste après la première écriture d'un journal neuf peut donc
    faire disparaître le fichier entier au redémarrage, alors que
    l'écriture a rendu la main normalement. Sur un VPS remis à zéro à
    chaque exécution, ce cas n'est pas exotique : c'est le premier.
    """
    fd = os.open(str(directory), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_durably(path, text: str, *, append: bool = False) -> None:
    """LA SEULE PRIMITIVE D'ÉCRITURE DURABLE DU MODULE.

    Ajout, mise de côté d'une fin illisible et écriture du remplaçant
    passent tous par ici. C'est délibéré : la même vérité — une écriture
    n'est durable que si l'entrée qui la référence l'est aussi — était
    tenue à la reprise et pas à l'ajout, alors que l'ajout tourne à chaque
    ordre et la reprise seulement après un plantage. Une propriété tenue à
    un endroit et pas à l'autre est la forme de défaut que ce projet paie
    en boucle ; elle n'a donc plus qu'un seul endroit.

    Ce que « durable » recouvre ici, dans l'ordre :

      1. l'arborescence manquante est créée, et CHAQUE entrée créée est
         rendue durable dans son parent ;
      2. les octets sont écrits, vidés du tampon de Python, puis `fsync`és
         — `flush()` seul ne vide que le tampon de Python, pas celui du
         noyau ;
      3. si le fichier vient d'être CRÉÉ, son entrée de répertoire est
         `fsync`ée à son tour.

    Le remplacement atomique reste chez l'appelant (`os.replace`), parce
    que lui seul sait quel fichier remplace quoi ; la synchronisation du
    répertoire qui le suit passe par `sync_directory`, la même fonction.
    """
    path = Path(path)
    _make_directory(path.parent)
    existed = path.exists()
    with open(path, "a" if append else "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    if not existed:
        sync_directory(path.parent)


def _make_directory(directory) -> None:
    """Crée l'arborescence manquante et rend durable chaque entrée créée.

    Créer `data/journal/` puis y écrire ne sert à rien si l'entrée
    `journal` elle-même n'a pas survécu : le fichier serait durable dans un
    répertoire qui n'existe plus.
    """
    directory = Path(directory)
    missing = []
    probe = directory
    while not probe.exists():
        missing.append(probe)
        probe = probe.parent
    if not missing:
        return
    directory.mkdir(parents=True, exist_ok=True)
    for created in reversed(missing):
        sync_directory(created.parent)


# --------------------------------------------------------------- le journal

class Journal:
    """Journal append-only. LE FICHIER EST L'ÉTAT ; rien n'est gardé en
    mémoire entre deux exécutions du processus.

    Une ligne ne se modifie jamais. Une correction est une ligne de plus,
    ce qui laisse voir ce qu'on croyait au moment où on le croyait.
    """

    def __init__(self, path):
        #: Aucune valeur par défaut : le journal vit HORS de l'arbre git,
        #: que le VPS remet à zéro à chaque exécution. Un défaut dans
        #: l'arbre disparaîtrait au déploiement suivant — c'est-à-dire
        #: exactement quand on a besoin de savoir ce qui était ouvert.
        self.path = Path(path)

    # -- écriture ------------------------------------------------------
    def append(self, record: dict) -> dict:
        """Ajoute une ligne et ne rend la main qu'une fois DURABLE.

        « Durable » passe par `write_durably`, qui est la SEULE primitive
        d'écriture de ce module — voir sa docstring pour ce que le mot
        recouvre, y compris la création du fichier.
        """
        event = record.get("event")
        if event not in EVENTS:
            raise ExecutionRefusal(
                f"événement inconnu {event!r} — la relecture l'ignorerait, "
                f"donc l'état reconstruit serait faux ({EVENTS})")
        record = dict(record)
        record.setdefault("t", int(time.time()))
        write_durably(self.path,
                      json.dumps(record, sort_keys=True, ensure_ascii=False)
                      + "\n", append=True)
        return record

    # -- lecture -------------------------------------------------------
    def read(self) -> list:
        """Les lignes, ou un refus.

        Une ligne illisible est le cas NORMAL d'un arrêt brutal : le
        processus est mort en écrivant. La sauter serait perdre exactement
        l'ordre dont on ignore le sort. On refuse, et l'opérateur reprend.
        """
        if not self.path.exists():
            return []
        out = []
        for n, line in enumerate(
                self.path.read_text(encoding="utf-8").split("\n"), 1):
            if not line.strip():
                continue
            try:
                out.append(json.loads(line))
            except ValueError as exc:
                raise ExecutionRefusal(
                    f"{self.path}:{n} illisible ({exc}) — probablement un "
                    "arrêt brutal pendant l'écriture. Cette ligne est "
                    "justement celle dont l'issue est inconnue : la sauter "
                    "reviendrait à déclarer plat un ordre peut-être passé. "
                    "Mettre la fin de fichier de côté, puis réconcilier")
        return out

    # -- reprise -------------------------------------------------------
    def quarantine_torn_tail(self) -> "dict | None":
        """Met de côté une fin de fichier illisible, SANS jamais détruire
        l'unique copie valide. Rend `None` s'il n'y a rien à reprendre.

        LA FONCTION QUI ENCAISSE UN PLANTAGE NE DOIT PAS EN CRAINDRE UN
        SECOND. Rouvrir en écriture le fichier qui PORTE l'état le vide dès
        l'ouverture : une panne à cet instant ne perd plus la ligne
        tronquée, elle perd tout l'historique des intentions, accusés,
        exécutions et réconciliations. C'est le défaut qui a coûté la
        livraison précédente, et il avait été établi par lecture faute de
        pouvoir tuer le processus au bon moment.

        L'ordre ci-dessous est le seul qui tienne, et chaque étape est
        durable avant que la suivante commence :

          1. la fin illisible est recopiée à part, et `fsync`ée ;
          2. le préfixe valide est écrit dans un fichier TEMPORAIRE, et
             `fsync`é ;
          3. le temporaire REMPLACE le journal — `os.replace` est atomique,
             donc il n'existe aucun instant où le chemin ne désigne pas un
             fichier complet ;
          4. le répertoire est `fsync`é, sinon le remplacement lui-même
             pourrait ne pas survivre.

        À n'importe quel point de panne, un fichier du répertoire porte le
        préfixe durable. Une reprise interrompue se relance ; elle ne se
        rattrape pas.

        Une fin de fichier syntaxiquement ENTIÈRE, même sans son saut de
        ligne, n'est pas illisible et reste dans le journal. Elle décrit un
        ordre peut-être parti : la garder BLOQUE le coin, alors que
        l'écarter le ferait croire libre et autoriserait un second envoi.
        """
        if not self.path.exists():
            return None
        raw = self.path.read_text(encoding="utf-8")
        cut = raw.rfind("\n")
        prefix, tail = raw[:cut + 1], raw[cut + 1:]
        if not tail.strip():
            return None
        try:
            json.loads(tail)
            return None                       # entière : rien à reprendre
        except ValueError:
            pass

        stamp = int(time.time() * 1000)
        kept = self.path.with_name(f"{self.path.name}.torn-{stamp}")
        write_durably(kept, tail)             # 1
        tmp = self.path.with_name(f"{self.path.name}.rewrite-{stamp}")
        write_durably(tmp, prefix)            # 2
        os.replace(tmp, self.path)            # 3 — atomique
        sync_directory(self.path.parent)      # 4
        return {"kept": str(kept), "bytes": len(tail),
                "next": ("réconcilier AVANT toute action : cette fin de "
                         "fichier décrivait un ordre dont l'issue est "
                         "inconnue")}


# ----------------------------------------------------------- l'état dérivé

def _at_least(current: str, phase: str) -> str:
    """Une phase ne recule jamais. C'est tout le modèle : l'ordre des cinq
    phases suffit, et aucune table d'arcs n'a à être inventée."""
    return phase if _RANK[phase] > _RANK[current] else current


def _derive(lines: list) -> dict:
    """UNE SEULE LECTURE DU JOURNAL, dont tout le reste dérive.

    Les ordres, l'exposition par coin, les coins indéterminés et les coins
    protégés sortent du même passage. La livraison précédente avait quatre
    fonctions qui reparcouraient les mêmes lignes séparément — quatre
    occasions de diverger, et elles ont divergé.
    """
    orders: dict = {}
    net: dict = {}
    murky_coins: set = set()
    protected: set = set()

    def _move(order, coin, delta):
        net[coin] = net.get(coin, 0.0) + delta
        order["filled"] += abs(delta)
        if abs(net[coin]) <= _EPS:
            # Une protection couvre l'exposition pour laquelle elle a été
            # dimensionnée. Passée à zéro, elle ne couvre plus rien : la
            # laisser valoir pour la position suivante serait une alerte
            # éteinte par un chemin plus lent.
            protected.discard(coin)

    for n, line in enumerate(lines, 1):
        event = line.get("event")
        if event not in EVENTS:
            raise ExecutionRefusal(
                f"journal ligne {n} : événement inconnu {event!r} — un "
                "événement que la relecture ignore disparaît de l'état")
        cloid = line.get("cloid")

        if event == "undetermined" and not cloid:
            coin = line.get("coin")
            if not coin:
                raise ExecutionRefusal(
                    f"journal ligne {n} : une indétermination sans coin ne "
                    "se borne à rien")
            (murky_coins.discard if line.get("resolved")
             else murky_coins.add)(coin)
            continue

        if event == "target":
            orders[cloid] = {
                "cloid": cloid, "coin": line.get("coin"),
                "side": 1 if line.get("side", 1) > 0 else -1,
                "qty": float(line.get("qty") or 0.0),
                "boundary": line.get("boundary"),
                "intent": line.get("intent"),
                "reduce_only": bool(line.get("reduce_only")),
                "kind": line.get("kind"),
                "phase": TARGET, "filled": 0.0,
                "closed": None, "undetermined": False}
            net.setdefault(line.get("coin"), 0.0)
            continue

        order = orders.get(cloid)
        if order is None:
            # L'INTENTION S'ÉCRIT AVANT L'APPEL RÉSEAU. Un ordre qui
            # apparaît déjà envoyé signifie qu'une ligne manque ou que
            # quelqu'un a court-circuité le journal : dans les deux cas on
            # ne sait pas ce qu'on a demandé.
            raise ExecutionRefusal(
                f"journal ligne {n} : {cloid} apparaît en {event!r} sans "
                "intention journalisée")

        if event == "ack":
            order["phase"] = _at_least(order["phase"], SUBMITTED)
        elif event == "fill":
            got = float(line.get("qty") or 0.0)
            total = float(line.get("total") or order["qty"] or 0.0)
            _move(order, order["coin"], got * order["side"])
            order["phase"] = _at_least(
                order["phase"],
                FILLED if order["filled"] >= total - _EPS else PARTIAL)
        elif event == "closed":
            order["closed"] = line.get("reason") or "closed"
        elif event == "undetermined":
            order["undetermined"] = not line.get("resolved")
        elif event == "reconciled":
            order["phase"] = _at_least(order["phase"], RECONCILED)
            order["undetermined"] = False
        elif event == "stop":
            protected.add(order["coin"])

    book: dict = {c: v for c, v in net.items() if c}
    for order in orders.values():
        if order["undetermined"]:
            murky_coins.add(order["coin"])
    for coin in murky_coins:
        book[coin] = UNDETERMINED
    return {"orders": orders, "exposure": book,
            "undetermined_coins": murky_coins, "protected": protected}


def rebuild(lines: list) -> dict:
    """{identifiant: ordre} — reconstruit du journal SEUL. C'est le
    redémarrage : l'état d'après est une FONCTION du fichier, jamais un
    souvenir."""
    return _derive(lines)["orders"]


def exposure(lines: list) -> dict:
    """{coin: exposition nette signée} — LA définition, et la seule.

    Le signe vient de `side`, et de lui seul : `side` est ce qui part vers
    l'exchange. Une fermeture `reduce_only` d'un long est un `side = −1`,
    donc −taille, donc zéro net. Prendre le signe une seconde fois sur
    `reduce_only` faisait afficher deux fois la taille après une clôture
    complète — « croire qu'on tient » là où il n'y a plus rien.

    Un coin indéterminé vaut `UNDETERMINED`, et il est PRÉSENT dans le
    livre : un coin absent se lit `0` par n'importe quel appelant.
    """
    return _derive(lines)["exposure"]


# ------------------------------------------------------------ l'exécuteur

class Executor:
    """Le noyau, au-dessus d'un journal et d'un transport injecté.

    Invariants tenus par le code, pas par l'appelant :

      1. rien ne part sur le réseau avant que l'intention soit DURABLE ;
      2. aucune exposition nouvelle sur un coin indéterminé ;
      3. aucun renvoi d'un identifiant déjà connu — quelle que soit son
         issue, et sans jamais s'appuyer sur la déduplication de
         l'exchange, qui n'a pas été vérifiée ;
      4. la réconciliation ne conclut RIEN qu'une lecture complète de
         l'exchange n'établisse.
    """

    def __init__(self, journal: Journal, transport, *, candidate: str):
        self.journal = journal
        self.transport = transport
        self.candidate = candidate

    # -- lecture --------------------------------------------------------
    def orders(self) -> dict:
        return _derive(self.journal.read())["orders"]

    def exposure(self) -> dict:
        return _derive(self.journal.read())["exposure"]

    def unprotected(self) -> list:
        """Coins dont l'exposition n'est ni nulle ni connue, et qu'aucun
        stop accepté ne couvre. Une exposition qu'on ne sait pas mesurer
        est la première à protéger, pas la dernière."""
        state = _derive(self.journal.read())
        out = []
        for coin, net in state["exposure"].items():
            if coin in state["protected"]:
                continue
            if net is UNDETERMINED or abs(net) > _EPS:
                out.append(coin)
        return sorted(out)

    # -- les trois portes d'envoi ---------------------------------------
    def open_position(self, *, coin: str, side: int, qty: float,
                      boundary: int) -> dict:
        """Journalise l'intention, PUIS envoie. Jamais l'inverse."""
        cloid = client_id(self.candidate, coin, boundary, "open")
        state = _derive(self.journal.read())
        if coin in state["undetermined_coins"]:
            raise ExecutionRefusal(
                f"{coin} est INDÉTERMINÉ — aucune exposition nouvelle tant "
                "que la lecture de l'exchange n'est pas exploitable. "
                "Travailler par-dessus une incertitude construit deux "
                "positions là où on en croit une")
        self._refuse_a_known_identifier(state, cloid)
        alive = [o["cloid"] for o in state["orders"].values()
                 if o["coin"] == coin and self._in_flight(o)]
        if alive:
            raise ExecutionRefusal(
                f"{coin} porte déjà un ordre en vol ({alive}) — réconcilier "
                "d'abord")
        return self._send(cloid=cloid, coin=coin, side=side, qty=qty,
                          boundary=boundary, intent="open", reduce_only=False)

    def protect(self, *, coin: str, boundary: int, trigger_px: float) -> dict:
        """Le stop vit CHEZ L'EXCHANGE, pas dans ce processus : un stop tenu
        côté client disparaît avec le processus, et c'est exactement au
        moment où l'exécuteur tombe qu'on en a besoin.

        Il FERME, donc il prend le sens inverse de la position et la taille
        de celle-ci. Et il n'est journalisé que s'il est ACCEPTÉ : une
        protection fantôme est pire qu'aucune, elle éteint l'alerte.
        """
        state = _derive(self.journal.read())
        net = state["exposure"].get(coin, 0.0)
        if net is UNDETERMINED:
            raise ExecutionRefusal(
                f"{coin} est INDÉTERMINÉ — un stop se dimensionne sur une "
                "exposition connue, jamais sur une supposition")
        if abs(net) <= _EPS:
            raise ExecutionRefusal(
                f"aucune exposition sur {coin} — un stop protège une "
                "position, il ne s'en invente pas une")
        cloid = client_id(self.candidate, coin, boundary, "protect")
        self._refuse_a_known_identifier(state, cloid)
        return self._send(cloid=cloid, coin=coin,
                          side=-1 if net > 0 else 1, qty=abs(net),
                          boundary=boundary, intent="protect",
                          reduce_only=True, kind="stop",
                          trigger_px=trigger_px)

    def close_position(self, *, coin: str, boundary: int) -> dict:
        """La sortie, dimensionnée par une lecture FRAÎCHE de l'exchange.

        Décision Vincent du 2026-09-02 : une sortie reduce-only reste
        permise sur un coin indéterminé — un garde qui empêche de se mettre
        à plat est un piège — mais sa taille et son sens viennent
        EXCLUSIVEMENT de cette lecture, jamais de notre livre, qui est
        justement ce dont on doute.

        Si la position de l'exchange n'est elle-même pas exploitable, aucun
        ordre automatique : le coin reste bloqué et l'intervention est
        explicite. Dimensionner une sortie sur une taille qu'on ne sait pas
        lire, c'est ouvrir une position en croyant en fermer une.
        """
        reading = self._read_exchange()
        net = None
        for row in reading["positions"]:
            if row.get("coin") != coin:
                continue
            value = row.get("net")
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ExecutionRefusal(
                    f"la position de {coin} rendue par l'exchange n'est pas "
                    f"exploitable ({value!r}) — aucun ordre automatique, "
                    "intervention explicite")
            net = float(value)
        if net is None:
            net = 0.0                     # lecture saine : il n'y a rien
        if abs(net) <= _EPS:
            return {"outcome": ACCEPTED, "cloid": None, "net": 0.0}

        cloid = client_id(self.candidate, coin, boundary, "close")
        self._refuse_a_known_identifier(_derive(self.journal.read()), cloid)
        return self._send(cloid=cloid, coin=coin,
                          side=-1 if net > 0 else 1, qty=abs(net),
                          boundary=boundary, intent="close",
                          reduce_only=True)

    def cancel_order(self, cloid: str) -> dict:
        """Annule un ordre. Les trois issues sont trois faits distincts.

        Un refus signifie que l'exchange ne connaît plus cet ordre : c'est
        déterministe, ça se rend à l'appelant, et RIEN n'est écrit sur le
        sort de l'ordre — il faut réconcilier pour l'apprendre. Le traiter
        comme une incertitude bloquerait un coin sans raison ; l'inverse
        déclarerait plat ce qui ne l'est pas.
        """
        order = self.orders().get(cloid)
        if order is None:
            raise ExecutionRefusal(f"{cloid} n'a aucune intention journalisée")
        answer = self.transport.cancel(cloid, order["coin"])
        outcome = _outcome(answer)
        if outcome == ACCEPTED:
            self.journal.append({"event": "closed", "cloid": cloid,
                                 "coin": order["coin"], "reason": "cancelled",
                                 "candidate": self.candidate})
            return {"outcome": ACCEPTED, "cloid": cloid}
        if outcome == REJECTED:
            return {"outcome": REJECTED, "cloid": cloid}
        self.journal.append({"event": "undetermined", "cloid": cloid,
                             "coin": order["coin"],
                             "why": "annulation sans réponse",
                             "candidate": self.candidate})
        raise ExecutionRefusal(
            f"{cloid} : annulation sans réponse — issue INDÉTERMINÉE, "
            "réconcilier avant toute action sur ce coin", outcome=UNKNOWN)

    # -- la réconciliation ----------------------------------------------
    def reconcile(self) -> dict:
        """Comparer notre vue à celle de l'exchange, et écrire l'écart.

        ELLE NE CONCLUT RIEN QU'UNE LECTURE COMPLÈTE N'ÉTABLISSE. Toute la
        lecture est validée AVANT qu'une seule ligne soit écrite : une
        réconciliation qui échoue au milieu laisserait un journal à moitié
        corrigé, c'est-à-dire un état que personne n'a jamais observé.

        Elle est idempotente : elle compare par identifiant et journalise
        des faits, jamais des deltas. La relancer donne le même état — ce
        qui est indispensable, parce qu'elle tourne précisément quand on ne
        sait plus combien de fois quelque chose a eu lieu.
        """
        reading = self._read_exchange()
        fills = reading["fills"]
        if not isinstance(fills, list):
            # Décision Vincent du 2026-09-02 : « jamais abouti » doit être
            # POSITIVEMENT établi. Sans historique d'exécutions lisible,
            # l'absence d'un ordre parmi les ordres ouverts ne dit rien —
            # il a pu être exécuté puis se fermer.
            raise ExecutionRefusal(
                "l'historique d'exécutions n'est pas rendu — rien ne peut "
                "être positivement établi, et l'absence d'un ordre parmi "
                "les ordres ouverts ne prouve pas qu'il n'a jamais abouti",
                outcome=UNKNOWN)

        murky, live = set(), set()
        for row in reading["open"]:
            if row.get("cloid"):
                live.add(row["cloid"])
                continue
            coin = row.get("coin")
            if not coin:
                raise ExecutionRefusal(
                    "l'exchange rend un ordre VIVANT qu'on ne sait même pas "
                    "situer : sans coin, l'indétermination ne se borne à "
                    "rien, et la borner quand même déclarerait sûres des "
                    "expositions qu'on ne sait pas situer", outcome=UNKNOWN)
            # Toute la réconciliation retrouve les ordres par leur
            # identifiant. Un ordre vivant SANS identifiant exploitable
            # n'est plus retrouvé — il serait alors résolu en « jamais
            # abouti », donc plat. Le coin entier devient indéterminé.
            murky.add(coin)

        got_by_id: dict = {}
        for row in fills:
            cloid = row.get("cloid")
            if cloid:
                got_by_id[cloid] = got_by_id.get(cloid, 0.0) + \
                    float(row.get("qty") or 0.0)

        # ---- à partir d'ici seulement, on écrit -----------------------
        state = _derive(self.journal.read())
        known = state["undetermined_coins"]
        for coin in sorted(murky - known):
            self.journal.append({
                "event": "undetermined", "coin": coin,
                "candidate": self.candidate,
                "why": ("l'exchange rend un ordre VIVANT sans identifiant "
                        "exploitable : l'exposition de ce coin n'est pas "
                        "mesurable")})
        for coin in sorted(known - murky):
            self.journal.append({"event": "undetermined", "coin": coin,
                                 "resolved": True, "candidate": self.candidate,
                                 "why": "lecture redevenue exploitable"})

        for cloid, order in sorted(state["orders"].items()):
            if order["phase"] == RECONCILED or order["coin"] in murky:
                continue
            got = got_by_id.get(cloid, 0.0)
            if got > order["filled"] + _EPS:
                self.journal.append({
                    "event": "fill", "cloid": cloid, "coin": order["coin"],
                    "qty": got - order["filled"], "total": order["qty"],
                    "candidate": self.candidate, "why": "établi par l'exchange"})
            if cloid in live:
                continue                     # toujours en vol, rien à clore
            if order["filled"] <= _EPS and got <= _EPS and not order["closed"]:
                self.journal.append({
                    "event": "closed", "cloid": cloid, "coin": order["coin"],
                    "reason": "never_landed", "candidate": self.candidate,
                    "why": ("absent des ordres ouverts ET absent d'un "
                            "historique d'exécutions lisible")})
            self.journal.append({"event": "reconciled", "cloid": cloid,
                                 "coin": order["coin"],
                                 "candidate": self.candidate})

        drift = self._drift(reading["positions"], murky)
        for row in drift:
            # Le désaccord ne se tranche pas en faveur de l'un des deux : il
            # rend le coin indéterminé, et le garde d'exposition nouvelle
            # fait le reste. Continuer à dimensionner sur un livre faux est
            # la manière la plus directe de dépasser la perte maximale.
            self.journal.append({
                "event": "undetermined", "coin": row["coin"],
                "candidate": self.candidate,
                "why": f"désaccord avec l'exchange : {json.dumps(row)}"})
        return {"outcome": ACCEPTED, "drift": drift,
                "undetermined_coins": sorted(murky | {d["coin"]
                                                      for d in drift})}

    def _drift(self, positions, murky) -> list:
        """La dérive se mesure sur le NET par coin, une seule fois, après
        réconciliation. Comparer ordre par ordre crie au désaccord dès
        qu'une position est portée par deux ordres, et tait un désaccord
        réel quand l'ordre qui la porte sort de la liste regardée."""
        theirs = {}
        for row in positions:
            value = row.get("net")
            if not isinstance(value, bool) and isinstance(value, (int, float)):
                theirs[row.get("coin")] = float(value)
        ours = _derive(self.journal.read())["exposure"]
        out = []
        for coin in sorted(set(ours) | set(theirs)):
            if coin in murky or ours.get(coin, 0.0) is UNDETERMINED:
                continue
            mine, yours = float(ours.get(coin, 0.0)), theirs.get(coin, 0.0)
            if abs(mine - yours) > 1e-9:
                out.append({"coin": coin, "ours": mine, "exchange": yours})
        return out

    # -- l'envoi, une seule porte ---------------------------------------
    def _send(self, *, cloid, coin, side, qty, boundary, intent,
              reduce_only, kind=None, trigger_px=None) -> dict:
        target = {"event": "target", "cloid": cloid, "coin": coin,
                  "side": side, "qty": qty, "boundary": boundary,
                  "intent": intent, "reduce_only": reduce_only,
                  "candidate": self.candidate}
        if kind:
            target["kind"] = kind
        self.journal.append(target)            # DURABLE avant le réseau

        order = {"cloid": cloid, "coin": coin, "side": side, "qty": qty,
                 "reduce_only": reduce_only}
        if kind:
            order["kind"] = kind
            order["trigger_px"] = trigger_px
        # `TransportUnavailable` traverse : rien n'est écrit sur le sort
        # d'un ordre dont l'exchange n'a jamais entendu parler.
        answer = self.transport.place(order)

        outcome = _outcome(answer)
        if outcome == REJECTED:
            self.journal.append({"event": "closed", "cloid": cloid,
                                 "coin": coin, "reason": "rejected",
                                 "candidate": self.candidate})
            return {"outcome": REJECTED, "cloid": cloid}
        if outcome != ACCEPTED:
            # L'ÉCHEC RÉSEAU NE DIT RIEN SUR L'ORDRE. Il peut être arrivé,
            # avoir été accepté, et la réponse s'être perdue.
            self.journal.append({"event": "undetermined", "cloid": cloid,
                                 "coin": coin, "candidate": self.candidate,
                                 "why": "envoi sans réponse exploitable"})
            raise ExecutionRefusal(
                f"{cloid} : envoi sans réponse — issue INDÉTERMINÉE, "
                "réconcilier avant toute action sur ce coin", outcome=UNKNOWN)

        self.journal.append({"event": "ack", "cloid": cloid, "coin": coin,
                             "candidate": self.candidate})
        if kind:
            self.journal.append({"event": "stop", "cloid": cloid,
                                 "coin": coin, "trigger_px": trigger_px,
                                 "candidate": self.candidate})
        got = answer.get("filled_qty")
        if got:
            # Un ordre au marché peut s'exécuter dans la réponse même. Ne
            # pas la lire laisserait une position ouverte face à une
            # exposition affichée à zéro jusqu'à la réconciliation.
            self.journal.append({"event": "fill", "cloid": cloid,
                                 "coin": coin, "qty": float(got),
                                 "total": qty, "candidate": self.candidate,
                                 "why": "exécuté à l'envoi"})
        return {"outcome": ACCEPTED, "cloid": cloid}

    # -- gardes ---------------------------------------------------------
    @staticmethod
    def _in_flight(order) -> bool:
        return (order["phase"] in _IN_FLIGHT and not order["closed"]) \
            or order["undetermined"]

    @staticmethod
    def _refuse_a_known_identifier(state, cloid) -> None:
        """AUCUN RENVOI, QUELLE QUE SOIT L'ISSUE CONNUE.

        Renvoyer un identifiant déjà journalisé reposerait sur une
        propriété NON DÉMONTRÉE : que l'exchange déduplique deux ordres au
        même identifiant. Si ce n'est pas le cas, un ordre déjà accepté
        part une seconde fois — un double ordre, avec du capital réel en
        face. Le coût est une entrée manquée à cette frontière ; le prix de
        l'autre choix est un ordre que personne n'a voulu.
        """
        if cloid in state["orders"]:
            raise ExecutionRefusal(
                f"{cloid} est déjà journalisé — aucun renvoi n'est permis "
                "sous une identité qui en désigne un premier. Une décision "
                "à une frontière ultérieure créera une nouvelle intention")

    def _read_exchange(self) -> dict:
        """Une lecture, ou un refus. Ne rien faire est le comportement
        CORRECT : agir sans savoir est la seule erreur qui coûte du
        capital."""
        answer = self.transport.snapshot()
        outcome = _outcome(answer)
        if outcome != ACCEPTED:
            raise ExecutionRefusal(
                f"lecture de l'exchange {outcome!r} — l'état reste "
                "INDÉTERMINÉ et rien n'est écrit", outcome=outcome)
        rows, positions = answer.get("open"), answer.get("positions")
        if not isinstance(rows, list) or not isinstance(positions, list) \
                or not all(isinstance(r, dict) for r in rows) \
                or not all(isinstance(p, dict) for p in positions):
            raise ExecutionRefusal(
                "lecture de l'exchange illisible — ce qu'on ne sait pas lire "
                "n'est jamais une liste vide", outcome=UNKNOWN)
        return {"open": rows, "positions": positions,
                "fills": answer.get("fills")}


def _outcome(answer) -> str:
    """L'issue d'un verbe, lue prudemment : ce qui n'est pas reconnu vaut
    INCONNU. Une réponse qu'on ne sait pas lire n'établit rien, et surtout
    pas un refus — un refus libère le coin, l'inconnu le bloque."""
    if not isinstance(answer, dict):
        return UNKNOWN
    outcome = answer.get("outcome")
    return outcome if outcome in (ACCEPTED, REJECTED, UNKNOWN) else UNKNOWN
