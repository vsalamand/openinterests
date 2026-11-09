"""LA REPRISE D'UNE TENTATIVE ROMPUE — le transcript de récupération.

Contrat de preuve L3 v1.2 consolidé, **§6.2** (les trois mesures du
transcript brisé) et **§6.3** (le transcript de récupération). Unité C,
premier morceau ; brief
`docs/history/tranches/2026-09-09-recuperation-tentative-rompue.md`.

POURQUOI CE MODULE EXISTE
--------------------------
`Recorder.reopen` refuse d'écrire sur une chaîne qui ne se relit pas, et il
a raison : §6.2 veut le transcript brisé IMMUABLE. Mais rien ne prenait le
relais — décision D3 du contrat du pilote, défaut F10. Sans reprise, une
campagne interrompue ne conclut jamais, et le premier ordre réel reste
bloqué derrière un chemin que personne n'a exercé.

CE QU'IL NE FAIT PAS
---------------------
Il ne rend **jamais** `FLAT_PROVEN` : le lecteur de §6.4 est la tranche
suivante, et une reprise qui conclurait elle-même serait un témoin qui juge
son propre témoignage. Il n'ouvre aucune tentative neuve — le rejeu est
§6.5. Il ne modifie aucun octet de `transcript.py`, `safety.py`,
`execution.py` ni `probe_port.py` : il les appelle.

TROIS FAITS NE SONT TENUS QU'UNE FOIS
--------------------------------------
le **schéma du genesis** — les six champs de §6.3 s'ajoutent par dérivation
de `transcript.OWN["genesis"]`, le temps d'écrire une ligne ; l'**inventaire**
§2ter.2.6 *(b)* — `Safety.inventory`, gelée ; la **mise à plat** —
`Safety.flatten`, dont l'ordre EST la preuve. En écrire une seconde version
ici ferait deux protocoles pour la seule garantie qui compte, et le jour où
ils divergent, l'un des deux déclare plat une position qui ne l'est pas.
"""
from __future__ import annotations

import contextlib
import secrets
from pathlib import Path

from . import probe as R
from . import transcript
from .execution import ExecutionRefusal, Executor, Journal
from .probe_port import ProbePort
from .safety import Safety

#: Le fichier DISTINCT du même répertoire de tentative (§6.3).
RECOVERY_TRANSCRIPT = "recovery-transcript.jsonl"

#: §6.3 — les champs propres au genesis de récupération, EN PLUS de ceux du
#: genesis ordinaire. Ils ne remplacent rien : ils s'ajoutent.
RECOVERS = ("recovers", "broken_transcript_sha", "broken_transcript_lines",
            "broken_transcript_bytes", "journal_sha_at_open",
            "journal_len_at_open")

#: §6.1 — les états de campagne. `NOT_RUN` n'en est pas un : il dit que la
#: reprise n'a pas eu lieu, ce qui n'est pas un verdict sur la tentative.
#: `FLAT_PROVEN` et `BLOCK_TERMINAL` sont nommés ici et rendus par le
#: lecteur de §6.4 ; cette unité ne sort jamais d'`ARMED`.
NOT_RUN, ARMED = "NOT_RUN", "ARMED"
FLAT_PROVEN, BLOCK_TERMINAL = "FLAT_PROVEN", "BLOCK_TERMINAL"


#: §6.1 — les verbes qui SIGNENT. Une `no_answer` sur l'un d'eux est une
#: rupture : l'appel est peut-être parti, et rien ne dit ce qu'il a fait.
#: Les six autres de `transcript.VERBS` sont des lectures `info`. Aucun
#: autre endroit du dépôt ne nomme cette liste : première définition.
SIGNED = ("place", "cancel", "withdraw")


def _cloids(plan) -> set:
    return {i["cloid"] for step in plan for i in step["intentions"]}


def is_an_exit(question) -> bool:
    """CETTE QUESTION EST-ELLE UNE SORTIE REDUCE-ONLY ? — lue sur ce que le
    port ÉCRIT (addendum 1.8 §2).

    Le port n'écrit aucun booléen dans une ligne locale (§3.4) : une sortie
    se reconnaît à sa règle de prix, celle de toute clôture — déclarée par
    le plan ou mintée par L2 à la mise à plat. Chercher `reduce_only` dans
    les arguments trouvait les lignes que les tests fabriquaient, jamais
    celles qu'un transcript réel porte."""
    return bool(question and question.get("verb") == "place"
                and (question.get("arguments") or {}).get("rule")
                == R.PRICE_RULE_CLOSE)


def exit_identities(lines) -> set:
    """Les `cloid` des sorties d'une chaîne — plan ou hors plan. Une sortie
    hors plan est celle que L2 minte : engagée, jamais « incohérente »."""
    return {(l.get("arguments") or {}).get("cloid")
            for l in lines if l.get("kind") == "call" and is_an_exit(l)}


# ============================================================================
# §6.2 — LES TROIS MESURES DU TRANSCRIPT BRISÉ
# ============================================================================

def _rupture(etat) -> "str | None":
    """§6.1 — la rupture, lue sur les CHAMPS LOCAUX du transcript.

    Jamais sur la conclusivité des corps. `transcript.conclusive` répond à
    une autre question — cet accusé autorise-t-il à ROUVRIR une
    exposition ? — à laquelle une lecture d'état répond « non » sans
    qu'aucune panne ait eu lieu. Prendre l'une pour l'autre ferait
    récupérer toute tentative qui se termine par une lecture, c'est-à-dire
    toutes, et la récupération perdrait tout sens en devenant le cas
    normal.
    """
    if etat["truncated"]:
        return "ligne illisible en fin de transcript"
    if not etat["chain"]:
        return "la chaîne du transcript ne se relit pas"
    lignes = etat["lines"]
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    rendus = {l.get("call_seq") for l in lignes
              if l.get("kind") in ("answer", "no_answer", "discard")}
    muets = sorted(s for s in appels if s not in rendus)
    if muets:
        # La question est écrite et rien ne suit : c'est le témoin qui
        # s'est tu, et l'appel est peut-être parti.
        return f"appel sans retour, `seq` {muets}"
    signes = sorted(l["call_seq"] for l in lignes
                    if l.get("kind") == "no_answer"
                    and (appels.get(l.get("call_seq")) or {}).get("verb")
                    in SIGNED)
    if signes:
        return f"`no_answer` sur un verbe signé, `call_seq` {signes}"
    return None


def broken_measures(directory) -> dict:
    """Les trois mesures §6.2, et le fait de savoir si la tentative est rompue.

    La taille en octets est celle du FICHIER ENTIER — une ligne tronquée en
    fin de fichier est un fait, et ses octets sont ce qui le dit.
    """
    chemin = Path(directory) / "transcript.jsonl"
    if not chemin.is_file():
        return {"broken": False, "why": f"aucun transcript en {chemin}"}
    etat = transcript.read(chemin)
    if not etat["lines"]:
        return {"broken": False, "why": f"transcript vide en {chemin}"}
    rupture = _rupture(etat)
    return {"broken": rupture is not None,
            "why": rupture or ("la tentative se relit et se conclut — ce "
                               "n'est pas une rupture ; un redémarrage "
                               "passe par `Recorder.reopen`"),
            "sha": transcript.digest_of(etat["lines"][-1]),
            "lines": len(etat["lines"]),
            "bytes": chemin.stat().st_size,
            "genesis": etat["lines"][0]}


# ============================================================================
# §6.3 — L'ENREGISTREUR DE RÉCUPÉRATION
# ============================================================================

@contextlib.contextmanager
def _genesis_admits_recovery():
    """La table du genesis, étendue LE TEMPS D'UNE LIGNE, puis rendue.

    L'alternative serait une seconde construction de ligne ici : deux
    chaînes, deux ancrages, deux règles de panne pour un seul fait — la
    surface jumelle que ce dépôt paie en boucle. La table reste fermée :
    elle reprend sa forme exacte à la sortie, y compris sur exception.
    """
    avant = transcript.OWN["genesis"]
    transcript.OWN["genesis"] = tuple(avant) + RECOVERS
    try:
        yield
    finally:
        transcript.OWN["genesis"] = avant


class RecoveryRecorder(transcript.Recorder):
    """Le témoin de la nouvelle incarnation. Fichier distinct, genesis étendu.

    Tout le reste — la chaîne, l'ancrage de chaque ligne, la règle §6.2 de
    l'écriture impossible, `may_call` — est celui du `Recorder`.
    """

    def __init__(self, *, directory, journal, genesis, measures, recovers):
        self.directory = Path(directory)
        self.path = self.directory / RECOVERY_TRANSCRIPT
        if self.path.exists():
            raise ExecutionRefusal(
                f"une récupération existe déjà en {self.path} ; §6.3 en "
                f"décrit UNE par tentative, et deux feraient deux origines "
                f"pour un même fait")
        self.journal = Path(journal)
        # §6.3 — identité d'incarnation NEUVE, tirée. Hériter de celle de
        # l'incarnation défaillante ferait passer deux processus pour un.
        self.incarnation = secrets.token_hex(16)
        self.broken = False
        self.owed_reread = False
        self._frozen = False
        self._gate = True
        self._seq = 0
        self._last = None
        self._lines = []
        #: L'ANCRAGE, LU AVANT TOUT APPEL — et UNE SEULE FOIS. §6.3 exige
        #: `journal_*_at_open` ; §3.1 met déjà `journal_len`/`journal_sha`
        #: sur la ligne. Deux lectures pour la même ligne pourraient
        #: diverger, et le lecteur ne saurait plus laquelle est l'ancre.
        self._at_open = None
        self._at_open = super()._journal_prefix()
        own = {champ: genesis[champ] for champ in transcript.OWN["genesis"]}
        own.update({"recovers": recovers,
                    "broken_transcript_sha": measures["sha"],
                    "broken_transcript_lines": measures["lines"],
                    "broken_transcript_bytes": measures["bytes"],
                    "journal_len_at_open": self._at_open[0],
                    "journal_sha_at_open": self._at_open[1]})
        try:
            with _genesis_admits_recovery():
                ligne = self._write("genesis", own)
        finally:
            self._at_open = None
        if ligne is None:
            # §6.2 à l'ouverture : la sonde n'agit pas là où elle ne peut
            # pas témoigner. Aucun appel ne partira.
            raise ExecutionRefusal(
                "le genesis de récupération ne s'écrit pas durablement — "
                "traçage impossible, et rien ne part sans trace")

    def _journal_prefix(self):
        """L'ancre du genesis ; le préfixe courant pour toutes les autres."""
        if self._at_open is not None:
            return self._at_open
        return super()._journal_prefix()


def _inventory(journal, plan, candidate) -> list:
    """§6.3 *(1)* — les `cloid` DU PLAN que L2 tient pour vivants.

    Reconstruit du journal, et de lui seul, par la fonction gelée. L'appel
    a lieu AVANT toute écriture de la reprise : le journal est donc bien
    celui que la panne a laissé, sans qu'il faille le tronquer.

    `candidate` ne sert pas à `orders()` — l'inventaire est une fonction du
    journal seul ; il est passé parce que `Executor` l'exige.
    """
    du_plan = _cloids(plan)
    garde = Safety(Executor(journal, None, candidate=candidate))
    return [c for c in garde.inventory() if c in du_plan]


# ============================================================================
# §6.3 (3) — LES LECTURES DE CLÔTURE, « DANS TOUS LES CAS »
# ============================================================================

def _closing_reads(port, transport, plan, exits) -> None:
    """Les cinq, chacune sous le verbe que §3.2 lui déclare.

    `openOrders` et `userFills` passent par le crochet `http` du transport
    gelé — le seam que `ProbePort.fills_by_time` emprunte déjà — et par la
    frontière de témoignage de CE port : une seconde frontière laisserait
    partir un appel sans trace le jour où la première se ferme.

    LE SORT DE CHAQUE SORTIE SE LIT AUSSI (addendum 1.8 §2) : celle que la
    tentative rompue portait, celle que cette reprise vient de minter. Une
    sortie sans statut relu laisserait ses fills sans `oid` et un ordre
    peut-être vivant hors de tout contrôle.
    """
    for cloid in sorted(_cloids(plan) | set(exits)):
        port.order_status(cloid)
    port.snapshot()
    user = transport.account_address
    for verbe in ("openOrders", "userFills"):
        corps = {"type": verbe, "user": user}
        port._witnessed(verbe, {}, lambda c=corps: transport._info(c))
    port.fills_by_time(0)


# ============================================================================
# LA REPRISE
# ============================================================================

def recover(*, directory, journal_path, transport, plan, candidate) -> dict:
    """Une incarnation neuve reprend la tentative rompue, et l'ENREGISTRE.

    L'ordre est le contrat : mesurer le brisé, ancrer le journal, ouvrir le
    témoin, inventorier, mettre à plat par L2 si besoin, lire la clôture.

    Elle ne rend jamais `FLAT_PROVEN` : §6.1 met toute rupture en `ARMED`,
    et seul le lecteur de §6.4 peut en sortir. Fermé par défaut.
    """
    directory = Path(directory)
    refus = {"state": NOT_RUN, "recovered": False, "inventory": []}
    mesures = broken_measures(directory)
    if not mesures["broken"]:
        return {**refus, "why": mesures["why"]}
    try:
        # L'ANCRAGE D'ABORD, et le refus d'une seconde récupération est
        # celui du constructeur — une seule frontière. `read` LÈVE sur une
        # fin de fichier illisible, le cas normal d'un arrêt brutal : sans
        # journal lisible, §6.4 ne tiendra jamais, et appeler quand même
        # serait une exposition sans ancre.
        journal = Journal(journal_path)
        journal.read()
        temoin = RecoveryRecorder(
            directory=directory, journal=journal_path,
            genesis=mesures["genesis"], measures=mesures,
            recovers=mesures["genesis"]["attempt"])
    except ExecutionRefusal as exc:
        return {**refus, "why": f"reprise impossible : {exc}"}

    port = ProbePort(transport=transport, recorder=temoin, plan=plan)
    inventaire = _inventory(journal, plan, candidate)
    # §6.3 (2) — LA MISE À PLAT EST INCONDITIONNELLE, et l'inventaire vide
    # est précisément le cas qui l'exigeait. L'inventaire liste les ORDRES
    # potentiellement vivants, pas les POSITIONS : un ordre exécuté en sort,
    # étant positivement terminal, tout en laissant une position ouverte.
    # Ne pas appeler L2 sur un inventaire vide, c'était ne rien neutraliser
    # après un fill — et le lecteur de §6.4 relisait ensuite une position
    # résiduelle qu'aucune sortie n'avait tentée. L'appeler ne coûte que
    # des lectures ; ne pas l'appeler coûte l'exposition.
    Safety(Executor(Journal(journal_path), port,
                    candidate=candidate)).flatten(
        "reprise après rupture — mise à plat inconditionnelle")
    # LES SORTIES DES DEUX CHAÎNES : la rompue, relue de ses octets, et
    # celle-ci, telle que le témoin l'a écrite jusqu'ici.
    rompues = transcript.read(directory / "transcript.jsonl")["lines"]
    _closing_reads(port, transport, plan,
                   exit_identities(rompues) | exit_identities(temoin._lines))
    return {"state": ARMED, "recovered": True, "why": None,
            "inventory": inventaire, "transcript": str(temoin.path)}


