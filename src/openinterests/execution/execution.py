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

DEUX IDENTIFIANTS, ET ILS NE DISENT PAS LA MÊME CHOSE (§2ter, lot L1)
----------------------------------------------------------------------
Le `cloid` est l'identité de l'INTENTION : nous le dérivons, il est écrit
avant tout appel réseau, et il ne prouve rien sur l'exchange. L'`oid` est
l'identité du FAIT D'EXCHANGE : l'exchange le donne à l'acceptation, et
c'est la SEULE clé que portent les ordres ouverts et les exécutions. Tout
le rapprochement passe donc par l'`oid` ; le `cloid` sert à retrouver
l'`oid` par `orderStatus` quand l'accusé s'est perdu.

Trois conséquences, et chacune a son test :

  - une réponse sans `oid` lisible N'EST PAS un accusé ;
  - un `oid` que le journal ne connaît pas rend le coin INDÉTERMINÉ — il
    n'est jamais ignoré, jamais attribué par ressemblance ;
  - `unknownOid` ne devient JAMAIS « jamais arrivé », et l'absence d'un
    ordre parmi les ordres ouverts n'établit rien. Seul un rejet positif
    de l'exchange établit la non-exécution.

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
Ni coupe-circuit, ni surveillance, ni porte pré-live, ni sonde testnet, ni
le protocole de mise à plat complet de §2ter.2.6 — `close_position` est
encore celui de #407, et L2 le supersédera. Cette livraison est un noyau
d'exécution vérifié, pas un exécuteur terminé — et les deux ne se
ressemblent que de loin.
"""
from __future__ import annotations

import hashlib
import json
import math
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
          "stop", "block", "unblock", "neutralise", "modify", "modified")

#: Le genre d'un ordre qui PROTÈGE. Une seule constante, et un seul
#: prédicat ci-dessous : la couche de sûreté rejetée en avait deux, et le
#: jour où deux prédicats divergent, un chemin croit protégée une position
#: que l'autre sait nue.
STOP = "stop"
#: Le genre d'un ordre qui VEND À SON PRIX une part de la position (Momentum
#: Testnet : le tiers vendu à la Target). Il réduit ; il ne protège jamais.
TAKE_PROFIT = "take_profit"

#: Les trois issues d'un verbe d'exchange, et rien d'autre. Ce qui n'est pas
#: reconnu vaut « inconnu » : la lecture prudente est la seule sûre.
ACCEPTED, REJECTED, UNKNOWN = "accepted", "rejected", "unknown"

_EPS = 1e-12


# ------------------------------------------- la taxonomie des statuts

#: Les sept classes de `MACHINE-V2.md` §2ter.4.3. Une classe dit ce que
#: l'exécuteur a le droit de CONCLURE, jamais ce qu'il aimerait croire.
STATUS_LIVE = "live"                    # `open` : en vie, rien n'est libéré
STATUS_TRIGGERED = "triggered"          # la suite n'est pas documentée
STATUS_EXECUTED = "executed"            # terminal, à rapprocher des fills
STATUS_CANCELLED = "cancelled"          # terminal, NE PROUVE PAS zéro fill
STATUS_REJECTED = "rejected_by_exchange"  # rejet positif : non-exécution
STATUS_ABSENT = "absent"                # `unknownOid` : INDÉTERMINÉ
STATUS_UNCLASSIFIED = "unclassified"    # tout le reste : UNKNOWN

#: Les seules classes qui autorisent à clore un ordre. `STATUS_ABSENT` n'en
#: est PAS : « ordre absent » n'est pas « ordre qui n'a jamais existé ».
TERMINAL_STATUS = (STATUS_EXECUTED, STATUS_CANCELLED, STATUS_REJECTED)

#: LA TABLE OFFICIELLE, RECOPIÉE DE §2ter.4.3 ET FERMÉE. Elle a été classée
#: « une fois pour toutes » : déplacer un statut d'une classe à l'autre
#: change ce que la machine s'autorise à conclure, donc c'est une révision
#: hashée de la spec, jamais une retouche de code.
STATUS_CLASSES = {
    "open": STATUS_LIVE,
    "triggered": STATUS_TRIGGERED,
    "filled": STATUS_EXECUTED,
    "canceled": STATUS_CANCELLED,
    "marginCanceled": STATUS_CANCELLED,
    "vaultWithdrawalCanceled": STATUS_CANCELLED,
    "openInterestCapCanceled": STATUS_CANCELLED,
    "selfTradeCanceled": STATUS_CANCELLED,
    "reduceOnlyCanceled": STATUS_CANCELLED,
    "siblingFilledCanceled": STATUS_CANCELLED,
    "delistedCanceled": STATUS_CANCELLED,
    "liquidatedCanceled": STATUS_CANCELLED,
    "scheduledCancel": STATUS_CANCELLED,
    "rejected": STATUS_REJECTED,
    "tickRejected": STATUS_REJECTED,
    "minTradeNtlRejected": STATUS_REJECTED,
    "perpMarginRejected": STATUS_REJECTED,
    "reduceOnlyRejected": STATUS_REJECTED,
    "badAloPxRejected": STATUS_REJECTED,
    "iocCancelRejected": STATUS_REJECTED,
    "badTriggerPxRejected": STATUS_REJECTED,
    "marketOrderNoLiquidityRejected": STATUS_REJECTED,
    "positionIncreaseAtOpenInterestCapRejected": STATUS_REJECTED,
    "positionFlipAtOpenInterestCapRejected": STATUS_REJECTED,
    "tooAggressiveAtOpenInterestCapRejected": STATUS_REJECTED,
    "openInterestIncreaseRejected": STATUS_REJECTED,
    "insufficientSpotBalanceRejected": STATUS_REJECTED,
    "oracleRejected": STATUS_REJECTED,
    "perpMaxPositionRejected": STATUS_REJECTED,
    "unknownOid": STATUS_ABSENT,
}

#: Les statuts qui sont un INCIDENT et pas un aléa. Le protocole complet
#: (mise à plat puis BLOCK, §2ter.2.6) appartient au lot suivant ; ici on
#: tient le minimum qui ne se rattrape pas : le coin ne se libère pas.
INCIDENT_STATUSES = frozenset({"liquidatedCanceled"})


def classify_status(status) -> str:
    """La classe d'un statut `orderStatus`, `UNKNOWN` par défaut.

    « Tout statut absent de cette table — Y COMPRIS TOUT STATUT AJOUTÉ PAR
    L'EXCHANGE APRÈS R4 — vaut `UNKNOWN`, coin INDÉTERMINÉ. » Deviner la
    classe d'un statut inconnu à sa ressemblance (« ça finit par
    `Canceled`, donc c'est une annulation ») est la manière la plus
    naturelle de libérer un coin sur un fait qu'on n'a pas lu.
    """
    if not isinstance(status, str):
        return STATUS_UNCLASSIFIED
    return STATUS_CLASSES.get(status, STATUS_UNCLASSIFIED)


def is_a_stop(order) -> bool:
    """LE SEUL PRÉDICAT « EST-CE UN STOP ? » DU SYSTÈME.

    Il répond sur les deux formes du même objet : l'ordre tel qu'il part
    vers le transport, et l'ordre tel que la relecture du journal le
    reconstruit. C'est délibéré — le troisième constat de la couche de
    sûreté rejetée (#409) était précisément deux prédicats pour cette
    question, un par chemin.
    """
    return isinstance(order, dict) and order.get("kind") == STOP


def read_quantity(value) -> "float | None":
    """Une quantité EXÉCUTÉE, ou `None` s'il n'y en a pas d'exploitable.

    Un nombre fini et positif, et rien d'autre. Le SENS d'une exposition est
    porté par `side`, jamais par la taille : une quantité négative ne
    perdrait pas l'information, elle l'INVERSERAIT — une ouverture longue de
    1 s'inscrirait comme un short de 1. Zéro, une chaîne, `NaN`, un booléen
    ne dimensionnent rien non plus, et une exécution qu'on ne sait pas
    mesurer laisse une position ouverte face à une exposition affichée à
    zéro.

    Le noyau ne fait pas confiance à son port : c'est ici que vit la
    justesse, et le port est injecté.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def read_oid(value) -> "int | None":
    """L'`oid` d'exchange, ou `None` s'il n'y en a pas d'exploitable.

    C'est un entier u64 (documenté). Une chaîne, un flottant, un booléen ne
    se rapprochent de rien : les accepter ferait échouer EN SILENCE le
    rapprochement des ordres ouverts et des exécutions, qui ne portent que
    cette clé.
    """
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


#: LA FENÊTRE DES FILLS D'`oid` INCONNU — §2ter.3.3, révision R9 : `Δ`, en
#: millisecondes, tant qu'aucune autre borne n'est mesurée. UNE SEULE
#: DÉFINITION : le lecteur final et le canary l'importent d'ici.
FILL_WINDOW_DELTA_MS = 24 * 3600 * 1000


def read_instant(value) -> "int | None":
    """Un instant entier et positif, ou `None` — même forme qu'un `oid` :
    un booléen, une chaîne ou un flottant ne datent rien."""
    return read_oid(value)


def fill_window_start(lines) -> "int | None":
    """`T0 − Δ` en millisecondes, `T0` étant la PREMIÈRE ligne du journal
    du run — celle qui précède la genèse de sa première tentative, si bien
    qu'une tentative rompue du même run reste dans la fenêtre.

    `None` dès qu'une ligne n'a pas d'instant lisible : sans départ sûr, il
    n'y a pas de fenêtre, et aucun fill n'est historique.
    """
    instants = [line.get("t") for line in lines]
    if not instants or any(read_instant(t) is None for t in instants):
        return None
    return instants[0] * 1000 - FILL_WINDOW_DELTA_MS


def historical_fill(when, start) -> bool:
    """Le fill est-il antérieur à la fenêtre `[T0 − Δ, T1 + Δ]` ?

    Vrai SEULEMENT pour un horodatage d'exchange entier, positif et
    strictement antérieur à `T0 − Δ` : la borne est incluse dans la
    fenêtre. Une date absente, mal typée ou négative n'est jamais
    historique ; une date postérieure est dans la fenêtre, ou incohérente,
    et bloque dans les deux cas.
    """
    return (start is not None and read_instant(when) is not None
            and when < start)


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
    #: LE COUPE-CIRCUIT, ARMÉ PAR DÉFAUT. C'est le DÉSARMEMENT qui est un
    #: fait positif : une machine qui n'a jamais rien journalisé n'a jamais
    #: rien désarmé non plus. L'armement n'a donc rien à écrire au
    #: démarrage — une ligne à écrire au lancement serait elle-même une
    #: fenêtre, entre le démarrage du processus et son `fsync`.
    blocked = True
    #: L'ANNUAIRE DU RAPPROCHEMENT : `oid` d'exchange → `cloid` d'intention.
    #: Il ne vient que du journal — jamais de la mémoire, jamais d'une
    #: ressemblance de coin, de taille ou de sens.
    by_oid: dict = {}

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

        if event in ("block", "unblock"):
            # Les deux SEULS verbes d'origine opérateur (§2ter.2.5). Ils ne
            # portent aucun ordre : ils arment et désarment la machine.
            blocked = event == "block"
            continue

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
                "phase": TARGET, "filled": 0.0, "oid": None,
                "closed": None, "undetermined": False,
                "neutralised": False,
                #: EVERY OID THE ORDER HAD (manual trade mandate §0decies: a modify gives a new oid under the same
                #: cloid) — its fills are counted on all of them; and a modify asked, not answered
                "oids": [], "modifying": None}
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
            # « Une réponse sans `oid` lisible n'est pas un accusé »
            # (§2ter.2.2). Un accusé amputé de sa clé décrirait un ordre
            # qu'on ne pourra plus jamais rapprocher : ni des ordres
            # ouverts, ni des exécutions, qui ne portent QUE l'`oid`.
            oid = read_oid(line.get("oid"))
            if oid is None:
                raise ExecutionRefusal(
                    f"journal ligne {n} : accusé sans `oid` exploitable "
                    f"({line.get('oid')!r}) — ce n'est pas un accusé, et "
                    "l'ordre qu'il décrit ne se rapproche de rien")
            if order["oid"] is not None and order["oid"] != oid:
                raise ExecutionRefusal(
                    f"journal ligne {n} : {cloid} porte déjà l'oid "
                    f"{order['oid']} et s'en voit attribuer {oid} — on ne "
                    "sait plus lequel porte la position ; l'ambiguïté se "
                    "refuse, elle ne se départage pas")
            if by_oid.get(oid, cloid) != cloid:
                raise ExecutionRefusal(
                    f"journal ligne {n} : l'oid {oid} désigne déjà "
                    f"{by_oid[oid]} — deux intentions sous une même "
                    "identité d'exchange rendraient chaque exécution "
                    "attribuable à deux ordres")
            order["oid"] = oid
            by_oid[oid] = cloid
            if oid not in order["oids"]:
                order["oids"].append(oid)
            order["phase"] = _at_least(order["phase"], SUBMITTED)
        elif event == "modify":
            #: A MODIFY ASKED, journaled before the network call: its size kept for the answer read later
            order["modifying"] = {"qty": float(line.get("qty") or order["qty"])}
        elif event == "modified":
            #: ITS ANSWER. Accepted: the order moves to the new oid under the same cloid — only a journaled modify does
            #: (an ack naming another oid is still refused above); refused or read unchanged: nothing moves
            if line.get("outcome") == "accepted":
                oid = read_oid(line.get("oid"))
                if oid is None:
                    raise ExecutionRefusal(
                        f"journal ligne {n} : modification acceptée sans `oid` exploitable "
                        f"({line.get('oid')!r})")
                if by_oid.get(oid, cloid) != cloid:
                    raise ExecutionRefusal(
                        f"journal ligne {n} : l'oid {oid} désigne déjà {by_oid[oid]} — une modification ne "
                        "rattache pas une identité d'exchange à deux intentions")
                order["oid"] = oid
                by_oid[oid] = cloid
                if oid not in order["oids"]:
                    order["oids"].append(oid)
                if line.get("qty") is not None:
                    order["qty"] = float(line["qty"])
            order["modifying"] = None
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
        elif event == "neutralise":
            # §2ter.2.6 (c) : la trace qu'une annulation a été ENVOYÉE.
            # Elle ne dit rien du sort de l'ordre — aucune réponse à une
            # annulation ne libère quoi que ce soit.
            order["neutralised"] = True

    # UNE PROTECTION N'EST PRÉSUMÉE EN PLACE QUE TANT QUE SON ORDRE VIT.
    # `triggered` en particulier n'est pas documenté au-delà de « Trigger
    # order triggered » (§2ter.4.3) : même `oid` ou ordre enfant, exécution
    # ou repos, nul ne sait. Un stop déclenché, clos ou indéterminé qui
    # continuerait de compter comme protection serait une alerte éteinte.
    #: UN STOP RAPPROCHÉ NE VIT PLUS : la réconciliation ne rapproche que
    #: ce que l'exchange dit terminal (annulé, exécuté) ; un stop remplacé
    #: puis annulé qui compterait encore laisserait la position nue sous
    #: une protection affichée (Momentum Testnet, stop suiveur).
    protected &= {o["coin"] for o in orders.values()
                  if is_a_stop(o) and not o["closed"]
                  and not o["undetermined"] and o["phase"] != RECONCILED}

    book: dict = {c: v for c, v in net.items() if c}
    for order in orders.values():
        if order["undetermined"]:
            murky_coins.add(order["coin"])
    for coin in murky_coins:
        book[coin] = UNDETERMINED
    return {"orders": orders, "exposure": book, "by_oid": by_oid,
            "undetermined_coins": murky_coins, "protected": protected,
            "blocked": blocked}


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

    def blocked(self) -> bool:
        """Le coupe-circuit est-il armé ? Une fonction du journal, comme
        tout le reste ; une relecture impossible LÈVE, et la couche de
        sûreté lit ce refus comme « armé »."""
        return _derive(self.journal.read())["blocked"]

    def protected(self) -> list:
        """Les coins qu'un stop VIVANT couvre. Un stop clos, indéterminé ou
        déclenché n'y est plus (§2ter.4.3)."""
        return sorted(_derive(self.journal.read())["protected"])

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

    def protect(self, *, coin: str, boundary: int, trigger_px: float,
                fresh: bool = False) -> dict:
        """Le stop vit CHEZ L'EXCHANGE, pas dans ce processus : un stop tenu
        côté client disparaît avec le processus, et c'est exactement au
        moment où l'exécuteur tombe qu'on en a besoin.

        Il FERME, donc il prend le sens inverse de la position et la taille
        de celle-ci. Et il n'est journalisé que s'il est ACCEPTÉ : une
        protection fantôme est pire qu'aucune, elle éteint l'alerte.
        """
        state = _derive(self.journal.read())
        net = state["exposure"].get(coin, 0.0)
        if net is UNDETERMINED and fresh:
            #: AN UNCERTAIN ORDER OUTCOME, THE POSITION READABLE (framing 61 §5.1, S1): asked explicitly, the stop is
            #: sized and sided by a FRESH reading of the exchange, as the exit is — never by the book in doubt. It is
            #: reduce-only: it can neither open nor enlarge. An unreadable position refuses here, nothing is sent
            net = next((row["net"] for row in self.reading()["positions"] if row["coin"] == coin), 0.0)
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

    def take_profit(self, *, coin: str, boundary: int, qty: float,
                    limit_px: float) -> dict:
        """Vendre UNE PART de la position à son prix : un ordre limite
        reduce-only qui repose chez l'exchange (Momentum Testnet, le tiers
        vendu à la Target).

        Il se dimensionne sur l'exposition CONNUE du journal, jamais
        au-delà : une part plus grande que la position n'en est pas une.
        Ce n'est pas une protection — il n'est jamais compté comme stop.
        """
        state = _derive(self.journal.read())
        net = state["exposure"].get(coin, 0.0)
        if net is UNDETERMINED:
            raise ExecutionRefusal(
                f"{coin} est INDÉTERMINÉ — une vente partielle se "
                "dimensionne sur une exposition connue")
        if abs(net) <= _EPS:
            raise ExecutionRefusal(
                f"aucune exposition sur {coin} — rien à vendre")
        size = read_quantity(qty)
        if size is None:
            raise ExecutionRefusal(
                f"quantité {qty!r} inexploitable pour une vente partielle")
        if size > abs(net) + _EPS:
            raise ExecutionRefusal(
                f"la part demandée ({size}) dépasse la position de {coin} "
                f"({abs(net)})")
        cloid = client_id(self.candidate, coin, boundary, "take_profit")
        self._refuse_a_known_identifier(state, cloid)
        return self._send(cloid=cloid, coin=coin,
                          side=-1 if net > 0 else 1, qty=size,
                          boundary=boundary, intent="take_profit",
                          reduce_only=True, kind=TAKE_PROFIT,
                          limit_px=limit_px)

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
        reading = self.reading()
        net = None
        for row in reading["positions"]:
            if row["coin"] == coin:
                net = row["net"]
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

    def reduce_position(self, *, coin: str, boundary: int, fraction, sz_decimals: int) -> dict:
        """RÉDUIRE (mandat swing, lot 4) : une PART de la position, en reduce-only, dimensionnée comme la
        sortie par une lecture FRAÎCHE de l'exchange — jamais par notre livre —, arrondie au pas du contrat
        vers le bas : jamais plus que la part demandée. Une part nulle n'envoie rien."""
        from decimal import ROUND_FLOOR, Decimal
        reading = self.reading()
        net = next((row["net"] for row in reading["positions"] if row["coin"] == coin), 0.0)
        step = Decimal(1).scaleb(-int(sz_decimals))
        qty = float((Decimal(str(abs(net))) * Decimal(str(fraction))).quantize(step, rounding=ROUND_FLOOR))
        if qty <= _EPS:
            return {"outcome": ACCEPTED, "cloid": None, "net": net, "qty": 0.0}
        cloid = client_id(self.candidate, coin, boundary, "reduce")
        self._refuse_a_known_identifier(_derive(self.journal.read()), cloid)
        return self._send(cloid=cloid, coin=coin, side=-1 if net > 0 else 1, qty=qty,
                          boundary=boundary, intent="reduce", reduce_only=True)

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
            # §2ter.2.6 (c) : « la réponse `success` est un ACCUSÉ
            # d'annulation À RÉCONCILIER ». Elle ne prouve ni annulation,
            # ni absence, ni fill — une annulation peut suivre une
            # exécution partielle. #407 écrivait ici `closed: cancelled`,
            # ce qui sortait l'ordre du vol et LIBÉRAIT son coin sur la
            # foi d'une réponse qui n'établit rien. Rien n'est donc écrit
            # sur son sort : il se lit en réconciliation, par `orderStatus`
            # et par les fills rapprochés par `oid`.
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

    def modify_orders(self, changes: list) -> list:
        """MODIFY ORDERS ON THE BOOK, IN ONE CALL (manual trade mandate §0decies; Testnet trial of 2026-11-08: a limit
        and its attached stop modified together, each keeping its cloid under a new oid).

        `changes`: `{cloid, qty, limit_px[, trigger_px]}` each. Refused before anything is sent: an order not
        journaled, without an oid, ended, already being modified, or on an undetermined coin. Each modify is journaled
        BEFORE the network call; then its answer: accepted (the new oid, the new size), refused (nothing moves), or no
        answer — the coin undetermined until reconciliation reads which oid lives. Never sent twice."""
        state = _derive(self.journal.read())
        requests = []
        for change in changes:
            cloid = change["cloid"]
            order = state["orders"].get(cloid)
            if order is None:
                raise ExecutionRefusal(f"{cloid} n'a aucune intention journalisée")
            if order["coin"] in state["undetermined_coins"]:
                raise ExecutionRefusal(
                    f"{order['coin']} est INDÉTERMINÉ — rien ne se modifie sur une incertitude")
            if order["oid"] is None or order["closed"] or order["phase"] == RECONCILED or order["undetermined"]:
                raise ExecutionRefusal(f"{cloid} n'est pas un ordre vivant connu — rien à modifier")
            if order["modifying"] is not None:
                raise ExecutionRefusal(f"{cloid} : une modification attend déjà sa réponse")
            requests.append({"cloid": cloid, "coin": order["coin"], "side": order["side"],
                             "qty": float(change["qty"]), "limit_px": float(change["limit_px"]),
                             "trigger_px": None if change.get("trigger_px") is None else float(change["trigger_px"]),
                             "reduce_only": order["reduce_only"], "kind": order["kind"],
                             #: THE REQUEST IT ANSWERS (consolidated review of lot B): its outcome read for it alone
                             "ref": change.get("ref")})
        for r in requests:
            self.journal.append({"event": "modify", "cloid": r["cloid"], "coin": r["coin"], "qty": r["qty"],
                                 "limit_px": r["limit_px"], "trigger_px": r["trigger_px"], "ref": r["ref"],
                                 "candidate": self.candidate})
        try:
            answers = self.transport.modify([{k: v for k, v in r.items() if k != "ref"} for r in requests])
        except Exception as exc:                            # noqa: BLE001 — after the call, nothing is established
            answers = [{"outcome": UNKNOWN, "why": f"{type(exc).__name__}"}] * len(requests)
        if not isinstance(answers, list) or len(answers) != len(requests):
            answers = [{"outcome": UNKNOWN, "why": "réponse de modification illisible"}] * len(requests)
        out, unknown = [], False
        for r, answer in zip(requests, answers):
            outcome = _outcome(answer)
            oid = read_oid(answer.get("oid")) if outcome == ACCEPTED else None
            if outcome == ACCEPTED and oid is not None:
                self.journal.append({"event": "modified", "cloid": r["cloid"], "coin": r["coin"],
                                     "outcome": "accepted", "oid": oid, "qty": r["qty"],
                                     "candidate": self.candidate})
                out.append({"outcome": ACCEPTED, "cloid": r["cloid"], "oid": oid})
            elif outcome == REJECTED:
                self.journal.append({"event": "modified", "cloid": r["cloid"], "coin": r["coin"],
                                     "outcome": "rejected", "why": str(answer.get("why") or "")[:300],
                                     "candidate": self.candidate})
                out.append({"outcome": REJECTED, "cloid": r["cloid"], "why": answer.get("why")})
            else:
                unknown = True
                self.journal.append({"event": "undetermined", "cloid": r["cloid"], "coin": r["coin"],
                                     "why": "modification sans réponse", "candidate": self.candidate})
                out.append({"outcome": UNKNOWN, "cloid": r["cloid"]})
        if unknown:
            raise ExecutionRefusal(
                "modification sans réponse — issue INDÉTERMINÉE, réconcilier avant toute action sur ce coin",
                outcome=UNKNOWN)
        return out

    # -- la consultation ------------------------------------------------
    def order_status(self, cloid: str) -> dict:
        """`orderStatus(user, cloid)` — RETROUVER un ordre par son identité
        d'intention, et ranger ce que l'exchange en dit.

        C'est le chemin de retour de l'accusé perdu (§2ter.2.3) : la requête
        accepte le `cloid` hexadécimal, et sa réponse établit l'association
        `cloid ↔ oid` A POSTERIORI. L'association est ÉCRITE, donc relue du
        journal au redémarrage et jamais d'un souvenir de processus.

        ELLE NE CLÔT RIEN. Une consultation est une lecture : elle apprend
        l'identité, et elle bloque le coin quand ce qu'elle lit ne permet
        pas de conclure. Rapprocher les exécutions et la position — donc
        libérer — appartient à `reconcile`, qui les lit dans la MÊME
        opération (§2ter.4.1).
        """
        state = _derive(self.journal.read())
        order = state["orders"].get(cloid)
        if order is None:
            raise ExecutionRefusal(f"{cloid} n'a aucune intention journalisée")
        seen = self._consult(cloid, order)
        for record in self._identity_records(cloid, order, seen):
            self.journal.append(record)
        return {"outcome": ACCEPTED, "status": seen["status"],
                "category": seen["category"],
                "oid": order["oid"] if order["oid"] is not None
                else seen["oid"]}

    def _consult(self, cloid, order) -> dict:
        """La lecture seule. Elle n'écrit rien : l'appelant écrit après
        avoir validé TOUTE sa lecture, jamais au milieu."""
        answer = self.transport.order_status(cloid)
        outcome = _outcome(answer)
        if outcome != ACCEPTED:
            raise ExecutionRefusal(
                f"{cloid} : consultation {outcome!r} — rien n'est établi, "
                "et rien n'est écrit", outcome=outcome)
        status = answer.get("status")
        oid = read_oid(answer.get("oid"))
        if oid is not None and order["oid"] is not None \
                and oid != order["oid"] and order.get("modifying") is None:
            # L'association a posteriori CONFIRME celle de l'accusé ; elle
            # ne la remplace pas. Deux `oid` pour une intention signifient
            # qu'on ne sait plus lequel porte la position.
            return {"status": status, "category": STATUS_UNCLASSIFIED,
                    "oid": None,
                    "why": (f"l'exchange rend l'oid {oid} pour {cloid}, "
                            f"accusé sous {order['oid']}")}
        return {"status": status, "category": classify_status(status),
                "oid": oid}

    def _identity_records(self, cloid, order, seen) -> list:
        """Ce qu'une consultation donne le droit d'écrire : l'association
        apprise, et l'indétermination quand rien ne permet de conclure.
        Jamais un sort."""
        out = []
        if seen["oid"] is not None and order["oid"] is None:
            out.append({"event": "ack", "cloid": cloid, "coin": order["coin"],
                        "oid": seen["oid"], "candidate": self.candidate,
                        "why": "association établie par orderStatus(cloid)"})
        if self._conclusive(order, seen) or order["undetermined"]:
            return out
        out.append({"event": "undetermined", "cloid": cloid,
                    "coin": order["coin"], "candidate": self.candidate,
                    "why": seen.get("why") or
                    f"statut {seen['status']!r} ({seen['category']}) — "
                    "rien n'est conclu"})
        return out

    @staticmethod
    def _never_existed(order) -> bool:
        """L'ordre que l'exchange a refusé À L'ENVOI, sans jamais lui donner
        d'identité.

        §2ter.4.2 *(i)* : `statuses[i].error` sans `oid` — « l'ordre n'a
        jamais existé chez l'exchange : c'est le seul “jamais arrivé” ». Le
        fait est déjà positif, et il n'y a pas d'`oid` par lequel une
        exécution pourrait lui être rattachée. L'interroger quand même
        rendrait `unknownOid`, donc INDÉTERMINÉ, donc un coin sain bloqué
        pour toujours par une réponse qui n'apprend rien.
        """
        return order["closed"] == "rejected" and order["oid"] is None

    @staticmethod
    def _conclusive(order, seen) -> bool:
        """Un statut permet-il de conclure quelque chose ?

        `open` : oui, l'ordre est vivant, rien n'est libéré. Un statut
        terminal : oui, sous réserve du rapprochement des exécutions. Tout
        le reste — `triggered`, `unknownOid`, un statut non classé, une
        annulation par liquidation, un ordre terminal sans `oid` pour le
        rapprocher — NON, et le coin reste INDÉTERMINÉ.
        """
        if seen["status"] in INCIDENT_STATUSES:
            return False
        if seen["category"] == STATUS_LIVE:
            return True
        if seen["category"] not in TERMINAL_STATUS:
            return False
        return (order["oid"] is not None) or (seen["oid"] is not None)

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
        reading = self.reading()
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

        lines = self.journal.read()
        state = _derive(lines)
        orders = state["orders"]
        start = fill_window_start(lines)

        # ---- 1. les ordres ouverts, lus par leur `oid` ----------------
        murky, live = set(), set()
        for row in reading["open"]:
            live.add(self._row_key(row, "un ordre VIVANT"))

        # ---- 2. la consultation de tout ordre que la lecture ne situe
        #         pas comme vivant. L'ABSENCE N'ÉTABLIT RIEN (§2ter.4.2) :
        #         seul l'exchange, interrogé, dit ce qu'un ordre est devenu.
        consulted: dict = {}
        for cloid, order in sorted(orders.items()):
            if order["phase"] == RECONCILED or self._never_existed(order):
                continue
            if order["oid"] is not None and order["oid"] in live and order["modifying"] is None:
                continue                     # l'exchange le montre vivant
            #: A MODIFY NOT ANSWERED IS ALWAYS ASKED: which oid lives decides its outcome
            consulted[cloid] = self._consult(cloid, order)

        # ---- 3. l'annuaire `oid` → intention, complété par ce que la
        #         consultation vient d'apprendre.
        by_oid, learned, moved = dict(state["by_oid"]), {}, {}
        for cloid, seen in sorted(consulted.items()):
            oid = seen["oid"]
            if oid is None:
                continue
            if orders[cloid]["modifying"] is not None and orders[cloid]["oid"] is not None:
                #: THE MODIFY'S OUTCOME, READ: the new oid lives (accepted) or the old one (unchanged)
                moved[cloid] = oid
            if by_oid.get(oid, cloid) != cloid:
                raise ExecutionRefusal(
                    f"l'oid {oid} désignerait à la fois {by_oid[oid]} et "
                    f"{cloid} — l'ambiguïté se refuse, elle ne se départage "
                    "pas", outcome=UNKNOWN)
            by_oid[oid] = cloid
            if orders[cloid]["oid"] is None:
                learned[cloid] = oid

        # ---- 4. ce que la lecture ne sait rattacher à aucune intention
        for row in reading["open"]:
            if read_oid(row.get("oid")) not in by_oid:
                murky.add(row["coin"])
        got_by_oid: dict = {}
        historical = []
        for row in fills:
            oid = self._row_key(row, "une EXÉCUTION")
            if oid not in by_oid and historical_fill(row.get("time"), start):
                # R9 : antérieur à la fenêtre du run. Publié, jamais
                # attribué, il ne bloque pas à lui seul — une position
                # qu'il porterait reste une dérive.
                historical.append(oid)
                continue
            if oid not in by_oid:
                # Quelqu'un porte cette position. #407 laissait tomber la
                # ligne en silence : elle disparaissait du livre, ce qui est
                # « croire plat ce qui ne l'est pas ».
                murky.add(row["coin"])
                continue
            got_by_oid[oid] = got_by_oid.get(oid, 0.0) + \
                float(row.get("qty") or 0.0)

        # ---- à partir d'ici seulement, on écrit -----------------------
        blocked = set()
        for cloid, oid in sorted(moved.items()):
            order = orders[cloid]
            changed = oid != order["oid"]
            self.journal.append({
                "event": "modified", "cloid": cloid, "coin": order["coin"],
                "outcome": "accepted" if changed else "unchanged",
                **({"oid": oid, "qty": order["modifying"]["qty"]} if changed else {}),
                "candidate": self.candidate,
                "why": "issue de la modification établie par orderStatus(cloid)"})
            if order["undetermined"] and self._conclusive(order, consulted[cloid]):
                self.journal.append({"event": "undetermined", "cloid": cloid, "coin": order["coin"],
                                     "resolved": True, "candidate": self.candidate,
                                     "why": "modification lue"})
            if changed:
                order["oid"] = oid
                order["oids"] = order["oids"] + [oid]
                order["undetermined"] = False
            elif self._conclusive(order, consulted[cloid]):
                order["undetermined"] = False
        for cloid, oid in sorted(learned.items()):
            self.journal.append({
                "event": "ack", "cloid": cloid, "coin": orders[cloid]["coin"],
                "oid": oid, "candidate": self.candidate,
                "why": "association établie par orderStatus(cloid)"})

        known = state["undetermined_coins"]
        for coin in sorted(murky - known):
            self.journal.append({
                "event": "undetermined", "coin": coin,
                "candidate": self.candidate,
                "why": ("l'exchange rend un ordre ou une exécution dont "
                        "l'`oid` n'est rattaché à aucune intention : "
                        "l'exposition de ce coin n'est pas mesurable")})
        for coin in sorted(known - murky):
            self.journal.append({"event": "undetermined", "coin": coin,
                                 "resolved": True, "candidate": self.candidate,
                                 "why": "lecture redevenue exploitable"})

        for cloid, order in sorted(orders.items()):
            if order["phase"] == RECONCILED or order["coin"] in murky:
                continue
            oid = order["oid"] if order["oid"] is not None \
                else learned.get(cloid)
            #: EVERY OID OF THE ORDER (a modify gives a new one): its fills on all of them
            oids = set(order["oids"]) | ({oid} if oid is not None else set())
            got = sum(got_by_oid.get(o, 0.0) for o in oids)
            if got > order["filled"] + _EPS:
                self.journal.append({
                    "event": "fill", "cloid": cloid, "coin": order["coin"],
                    "qty": got - order["filled"], "total": order["qty"],
                    "candidate": self.candidate, "why": "établi par l'exchange"})
            if oid is not None and oid in live:
                continue                     # toujours en vol, rien à clore
            seen = consulted.get(cloid)
            if seen is None:
                if self._never_existed(order):
                    # Le refus à l'envoi a DÉJÀ établi le fait, positivement
                    # (§2ter.4.2 (i)) : il ne reste rien à demander.
                    self.journal.append({"event": "reconciled",
                                         "cloid": cloid,
                                         "coin": order["coin"],
                                         "candidate": self.candidate})
                continue                     # sinon : vivant, rien à clore
            if seen["category"] == STATUS_LIVE:
                continue                     # l'exchange le dit en vie
            if not self._conclusive(order, seen):
                # `unknownOid`, `triggered`, statut non classé, incident :
                # rien n'est conclu, et surtout pas « jamais abouti ».
                blocked.add(order["coin"])
                if not order["undetermined"]:
                    self.journal.append({
                        "event": "undetermined", "cloid": cloid,
                        "coin": order["coin"], "candidate": self.candidate,
                        "why": seen.get("why") or
                        f"statut {seen['status']!r} ({seen['category']}) — "
                        "rien n'est conclu"})
                continue
            if seen["category"] == STATUS_REJECTED and got > _EPS:
                # « un fill trouvé est un désaccord » (§2ter.4.2).
                blocked.add(order["coin"])
                self.journal.append({
                    "event": "undetermined", "cloid": cloid,
                    "coin": order["coin"], "candidate": self.candidate,
                    "why": (f"rejet {seen['status']!r} démenti par "
                            f"{got} exécuté(s) sur l'oid {oid}")})
                continue
            if seen["category"] == STATUS_REJECTED and not order["closed"]:
                self.journal.append({
                    "event": "closed", "cloid": cloid, "coin": order["coin"],
                    "reason": "rejected", "candidate": self.candidate,
                    "why": (f"rejet positif de l'exchange : "
                            f"{seen['status']!r}")})
            self.journal.append({"event": "reconciled", "cloid": cloid,
                                 "coin": order["coin"],
                                 "candidate": self.candidate})

        murky |= blocked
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
        # CE QUI EST RENDU EST UNE LECTURE DU JOURNAL, pas un compte tenu
        # à côté. Les deux divergeaient sur un chemin bien réel : accusé
        # perdu, `orderStatus(cloid)` retrouve l'`oid`, l'ordre est
        # partiellement exécuté et TOUJOURS ouvert, la lecture concorde de
        # bout en bout — rien n'était trouble du point de vue de la lecture,
        # donc le rapport disait « aucun coin indéterminé », alors que
        # l'ordre porte encore l'indétermination de son accusé perdu et que
        # l'exposition relue vaut UNDETERMINED. Un appelant qui croit le
        # rapport travaille alors par-dessus une incertitude.
        return {"outcome": ACCEPTED, "drift": drift,
                "historical_fills": historical,
                "undetermined_coins": sorted(
                    _derive(self.journal.read())["undetermined_coins"])}

    @staticmethod
    def _position_row(row) -> dict:
        """Une ligne de position, ou un refus de la lecture ENTIÈRE.

        Le nom doit être un NOM. `123` et `True` sont « vrais » au sens de
        Python et ne désignent aucun instrument : une position rangée sous
        eux ne correspond à rien quand la sortie cherche son coin, la
        boucle ne trouve rien, et la sortie conclut « il n'y a rien » sur
        un compte qui porte une position. C'est l'unique erreur qui coûte,
        atteinte par le chemin le plus discret : une valeur mal typée dans
        une lecture par ailleurs propre.

        La taille, elle, est SIGNÉE — c'est le sens de l'exposition — mais
        elle doit être un nombre fini.
        """
        coin = row.get("coin")
        if not isinstance(coin, str) or not coin:
            raise ExecutionRefusal(
                f"l'exchange rend une position qu'on ne sait pas nommer "
                f"({coin!r}) — une exposition qu'on ne sait pas situer ne "
                "se borne à rien", outcome=UNKNOWN)
        value = row.get("net")
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            raise ExecutionRefusal(
                f"la position de {coin} rendue par l'exchange n'est pas "
                f"exploitable ({value!r}) — aucun ordre automatique, "
                "intervention explicite", outcome=UNKNOWN)
        return {"coin": coin, "net": float(value)}

    @staticmethod
    def _row_key(row, what) -> int:
        """L'`oid` d'une ligne de lecture, ou un refus de la lecture ENTIÈRE.

        §2ter.3.4 : « une ligne sans `oid` lisible (ou sans coin) rend la
        lecture entière inutilisable : UNKNOWN, jamais filtrée ».
        `openOrders` et `userFills` portent l'`oid` — son absence est une
        réponse malformée, pas un ordre anonyme, et la filtrer ferait
        disparaître ce qu'elle décrivait.
        """
        oid = read_oid(row.get("oid"))
        if oid is None:
            raise ExecutionRefusal(
                f"l'exchange rend {what} sans `oid` exploitable "
                f"({row.get('oid')!r}) — la lecture entière est "
                "inutilisable ; ce qu'on ne sait pas lire n'est jamais une "
                "liste vide", outcome=UNKNOWN)
        got = row.get("qty")
        if got is not None and read_quantity(got) is None:
            # UNE SEULE RÈGLE, ET C'EST `read_quantity`. La version
            # précédente désamorçait ce refus pour une taille EXACTEMENT
            # nulle (`and got != 0`), alors que la même question tranchée
            # dix lignes plus haut refuse zéro : la même vérité tenue par
            # deux critères différents dans le même fichier — la forme de
            # défaut que ce projet paie en boucle, trouvée ici par le gate
            # QA. Une exécution nulle ne dimensionne rien, et un ordre
            # ouvert de taille nulle n'est pas ouvert.
            raise ExecutionRefusal(
                f"l'exchange rend {what} d'une taille inexploitable "
                f"({got!r}) — une quantité négative ne perdrait pas "
                "l'information, elle l'inverserait ; une quantité nulle ne "
                "dimensionne rien", outcome=UNKNOWN)
        if not isinstance(row.get("coin"), str) or not row.get("coin"):
            raise ExecutionRefusal(
                f"l'exchange rend {what} qu'on ne sait même pas situer : "
                "sans coin, l'indétermination ne se borne à rien, et la "
                "borner quand même déclarerait sûres des expositions qu'on "
                "ne sait pas situer", outcome=UNKNOWN)
        return oid

    def _drift(self, positions, murky) -> list:
        """La dérive se mesure sur le NET par coin, une seule fois, après
        réconciliation. Comparer ordre par ordre crie au désaccord dès
        qu'une position est portée par deux ordres, et tait un désaccord
        réel quand l'ordre qui la porte sort de la liste regardée."""
        theirs = {row["coin"]: row["net"] for row in positions}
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
              reduce_only, kind=None, trigger_px=None,
              limit_px=None) -> dict:
        # §2ter.2.6 (a) : COUPE-CIRCUIT ARMÉ → AUCUNE INTENTION NON
        # REDUCE-ONLY NE PART. Le garde vit à l'unique porte d'envoi, avant
        # que quoi que ce soit soit journalisé : un garde placé plus loin
        # laisserait une intention derrière lui. Une sortie et une
        # re-protection restent permises — un garde qui empêche de se
        # mettre à plat est un piège.
        if not reduce_only and _derive(self.journal.read())["blocked"]:
            raise ExecutionRefusal(
                f"coupe-circuit ARMÉ — aucune exposition nouvelle sur "
                f"{coin} ; seules une sortie et une protection reduce-only "
                "restent permises")
        target = {"event": "target", "cloid": cloid, "coin": coin,
                  "side": side, "qty": qty, "boundary": boundary,
                  "intent": intent, "reduce_only": reduce_only,
                  "candidate": self.candidate}
        if kind:
            target["kind"] = kind
        self.journal.append(target)            # DURABLE avant le réseau

        order = {"cloid": cloid, "coin": coin, "side": side, "qty": qty,
                 "reduce_only": reduce_only}
        if kind == STOP:
            order["kind"] = kind
            order["trigger_px"] = trigger_px
        elif kind:
            order["kind"] = kind
            order["limit_px"] = limit_px
        # `TransportUnavailable` traverse : rien n'est écrit sur le sort
        # d'un ordre dont l'exchange n'a jamais entendu parler.
        answer = self.transport.place(order)

        outcome = _outcome(answer)
        #: UNE SORTIE AU MARCHÉ NOMME SON PRIX MÉDIAN DE RÉFÉRENCE ET SA LIMITE (Mainnet readiness plan, M1) ; un prix
        #: médian non lu est écrit `null` — la limite de la preuve, dite, jamais un prix supposé
        bound = {k: answer[k] for k in ("reference_mid", "limit_px")
                 if isinstance(answer, dict) and k in answer}
        if outcome == REJECTED:
            #: LA RAISON DE L'EXCHANGE EST GARDÉE : « non exécuté à son prix »
            #: et « refusé » ne se disent pas de la même façon à l'humain.
            self.journal.append({"event": "closed", "cloid": cloid,
                                 "coin": coin, "reason": "rejected",
                                 "why": str(answer.get("why") or "")[:300],
                                 "candidate": self.candidate, **bound})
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

        oid = read_oid(answer.get("oid"))
        if oid is None:
            # §2ter.2.2 : « une réponse sans `oid` lisible n'est pas un
            # accusé ». Le ranger dans « accepté » donnerait un ordre qu'on
            # croit soumis et qu'on ne pourra plus retrouver — ni parmi les
            # ordres ouverts, ni parmi les exécutions. L'issue est INCONNUE,
            # et `orderStatus(cloid)` est le seul chemin de retour.
            self.journal.append({"event": "undetermined", "cloid": cloid,
                                 "coin": coin, "candidate": self.candidate,
                                 "why": "accusé sans `oid` exploitable"})
            raise ExecutionRefusal(
                f"{cloid} : accusé sans `oid` exploitable "
                f"({answer.get('oid')!r}) — ce n'est pas un accusé ; issue "
                "INDÉTERMINÉE, retrouver l'ordre par `orderStatus(cloid)`",
                outcome=UNKNOWN)

        self.journal.append({"event": "ack", "cloid": cloid, "coin": coin,
                             "oid": oid, "candidate": self.candidate, **bound})
        if kind == STOP:
            self.journal.append({"event": "stop", "cloid": cloid,
                                 "coin": coin, "trigger_px": trigger_px,
                                 "candidate": self.candidate})
        got = answer.get("filled_qty")
        if got is not None:
            # Un ordre au marché peut s'exécuter dans la réponse même. Ne
            # pas la lire laisserait une position ouverte face à une
            # exposition affichée à zéro jusqu'à la réconciliation.
            #
            # Mais une quantité qu'on ne sait pas lire ne se dimensionne
            # PAS. L'ordre est accusé, donc il existe ; son exécution est
            # INDÉTERMINÉE, et un nombre inventé — négatif surtout —
            # inverserait l'exposition dans le journal.
            done = read_quantity(got)
            if done is None:
                self.journal.append({
                    "event": "undetermined", "cloid": cloid, "coin": coin,
                    "candidate": self.candidate,
                    "why": f"quantité exécutée inexploitable ({got!r})"})
                raise ExecutionRefusal(
                    f"{cloid} : accusé avec une quantité exécutée "
                    f"inexploitable ({got!r}) — l'ordre existe, son "
                    "exécution est INDÉTERMINÉE ; réconcilier",
                    outcome=UNKNOWN)
            self.journal.append({"event": "fill", "cloid": cloid,
                                 "coin": coin, "qty": done,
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

    def reading(self) -> dict:
        """UNE LECTURE VALIDÉE DE L'EXCHANGE, ou un refus.

        C'est la SEULE fonction qui répond à « cette lecture est-elle
        exploitable ? ». Tout ce qui conclut sur des positions, des ordres
        ouverts ou des exécutions passe par ici — la réconciliation, la
        sortie, la dérive, et la couche de sûreté au-dessus. Deux fonctions
        pour cette question finiraient par diverger, et le jour où elles
        divergent, l'une conclut sur une réponse que l'autre aurait
        refusée.

        Ne rien faire est le comportement CORRECT : agir sans savoir est la
        seule erreur qui coûte du capital.
        """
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
        # LA LECTURE EST VALIDÉE UNE FOIS, ICI. Une règle tenue à un
        # endroit et pas à l'autre est la forme de défaut que ce projet
        # paie en boucle : la sortie, la dérive et la réconciliation lisent
        # donc toutes les mêmes lignes, déjà éprouvées.
        return {"open": rows, "positions": [self._position_row(p)
                                            for p in positions],
                "fills": answer.get("fills")}


def _outcome(answer) -> str:
    """L'issue d'un verbe, lue prudemment : ce qui n'est pas reconnu vaut
    INCONNU. Une réponse qu'on ne sait pas lire n'établit rien, et surtout
    pas un refus — un refus libère le coin, l'inconnu le bloque."""
    if not isinstance(answer, dict):
        return UNKNOWN
    outcome = answer.get("outcome")
    return outcome if outcome in (ACCEPTED, REJECTED, UNKNOWN) else UNKNOWN
