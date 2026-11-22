"""LE JOURNAL SÉCURISÉ — sa chaîne, et son écrivain unique.

`MACHINE-V2.md` §2quinquies.5.1. Lot L4a-1, morceau T1b-i ; brief
`docs/tranches/2026-09-12-l4a1-t1b-i-journal-chaine-verrou.md`.

CE QUE CE MODULE NE FAIT PAS
------------------------------
Il ne **publie** rien. Une ligne visible n'est pas une ligne durable pour
un lecteur : §2quinquies.5.2 en fait une garantie à part, avec sa
procédure en trois temps et son écrivain brisé, et c'est T1b-ii.

Le lecteur d'ici ne rend donc qu'une **intégrité** : la chaîne tient, ou
elle est indéterminée. Aucun de ses verdicts ne dit qu'une décision est
approuvée, publiée ou consommable — ce vocabulaire n'existe pas dans ce
fichier, et rien ici ne peut l'exprimer.
"""
from __future__ import annotations

import fcntl
import hashlib
from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path

from ..execution import ExecutionRefusal, write_durably

#: LES TROIS VERDICTS DU LECTEUR, ET RIEN D'AUTRE. Vocabulaire fermé :
#: aucun ne porte d'approbation, et un quatrième ne s'ajoute pas sans
#: décider ce qu'il autorise.
INTACT, INDETERMINE, ABSENT = "intact", "indéterminé", "absent"
VERDICTS = (INTACT, INDETERMINE, ABSENT)

#: Les trois champs que la chaîne ajoute au corps d'une ligne.
CHAIN = ("seq", "prev_sha256", "sha")

#: L'empreinte du « rien » qui précède la première ligne.
GENESIS = "0" * 64


def physical(path) -> Path:
    """Le chemin PHYSIQUE : liens symboliques résolus, `..` aplati.

    Deux chemins peuvent désigner le même fichier — un lien, un détour par
    `..`, un chemin relatif. Juger sur le texte du chemin laisserait deux
    écrivains se croire seuls sur un même inode.
    """
    return Path(os.path.realpath(str(path)))


def inside_a_git_tree(path) -> bool:
    """Le fichier est-il sous un arbre git ? Worktrees COMPRIS.

    Dans un worktree, `.git` est un FICHIER, pas un répertoire : tester
    `is_dir()` y répondrait « non » et laisserait un registre se faire
    committer, diffé, puis réécrire par un rebase.

    La question se pose sur le chemin PHYSIQUE : un lien posé hors de
    l'arbre mais pointant dedans y mène tout autant.
    """
    reel = physical(path)
    for parent in [reel, *reel.parents]:
        if (parent / ".git").exists():
            return True
    return False


def _sha(ligne: dict) -> str:
    """L'empreinte d'une ligne, calculée sur tout SAUF `sha`."""
    corps = {k: v for k, v in ligne.items() if k != "sha"}
    return hashlib.sha256(
        json.dumps(corps, sort_keys=True, ensure_ascii=False,
                   separators=(",", ":")).encode("utf-8")).hexdigest()


#: A PAGE READS EACH REGISTRY ONCE (Vincent, 2026-11-04 : la vue de SOL relisait les registres 17 fois, 0,52 s sur
#: 1,35 s, chaîne vérifiée à chaque fois) : dans la portée d'un affichage (`shared_reads`), un journal inchangé depuis
#: sa lecture — même taille, même date — sert à nouveau ; une ligne ajoutée le fait relire. Hors de cette portée, un
#: appui, toute lecture est entière. Une variable de contexte, chaque requête la sienne, aucun fil ici.
_SHARED: "ContextVar[dict | None]" = ContextVar("openinterests_registry_reads", default=None)


@contextmanager
def shared_reads():
    """La portée d'un affichage : chaque journal lu une fois tant qu'il ne change pas ; une portée dans une autre
    garde celle d'avant."""
    if _SHARED.get() is not None:
        yield
        return
    jeton = _SHARED.set({})
    try:
        yield
    finally:
        _SHARED.reset(jeton)


def read(path) -> dict:
    """`_read_fresh`, ou, dans la portée d'un affichage, sa lecture précédente du même journal inchangé."""
    partage = _SHARED.get()
    if partage is None:
        return _read_fresh(path)
    chemin = physical(path)
    try:
        st = chemin.stat()
        cle = (str(chemin), st.st_mtime_ns, st.st_size)
    except OSError:
        return _read_fresh(path)
    if cle not in partage:
        partage[cle] = _read_fresh(path)
    return dict(partage[cle])


#: `{chemin: (octets vérifiés, leur empreinte, leurs lignes)}` — un journal INTACT seulement, dans ce processus
_VERIFIED: dict = {}


def _read_fresh(path) -> dict:
    """L'état du journal : `{"verdict", "lines", "why"}`, et rien de plus.

    ABSENT N'EST PAS VIDE. « Je n'ai pas pu lire » et « il n'y a rien »
    sont deux faits, et les confondre ferait passer un fichier disparu
    pour un journal sans histoire.

    Une chaîne rompue ou une fin tronquée rend **indéterminé** : le
    lecteur ne répare pas, et surtout **ne tronque pas** — supprimer la
    fin illisible ferait disparaître le doute avec elle.
    """
    chemin = physical(path)
    if not chemin.is_file():
        return {"verdict": ABSENT, "lines": (), "why": f"aucun fichier en {chemin}"}
    octets = chemin.read_bytes()
    #: VÉRIFIÉ UNE FOIS PAR PROCESSUS, PUIS PAR SES LIGNES NOUVELLES (Vincent, 2026-11-04 : le journal du pilote papier,
    #: 19 600 lignes, relu et revérifié 19 fois par minute — 372 804 empreintes) : les octets déjà vérifiés se
    #: reconnaissent à leur empreinte ; identiques, seules les lignes qui les suivent sont lues et vérifiées, chaînées
    #: depuis la dernière. Le moindre changement de ces octets — une ligne altérée, même à longueur égale, un fichier
    #: raccourci — fait tout revérifier
    deja = _VERIFIED.get(str(chemin))
    if (deja is not None and len(octets) >= deja[0]
            and hashlib.sha256(octets[:deja[0]]).digest() == deja[1]):
        lignes, precedent, debut = list(deja[2]), (deja[2][-1]["sha"] if deja[2] else GENESIS), deja[0]
    else:
        lignes, precedent, debut = [], GENESIS, 0
    #: LE TEXTE TENU UNE FOIS (2026-11-04 : la lecture du journal papier, 32 Mo, culminait à 246 Mo pour 110 Mo de
    #: lignes — octets, texte et lignes de texte tenus ensemble pendant l'analyse ; l'exécution papier touchait sa limite
    #: de 200 Mo à chaque minute) : chacun est lâché dès qu'il a servi, le découpage et les contrôles restent les mêmes
    taille, empreinte = len(octets), hashlib.sha256(octets).digest()
    brut = octets[debut:].decode("utf-8", errors="replace")
    del octets
    textes = brut.splitlines(keepends=True)
    del brut
    try:
        for ligne in _verified(_consumed(textes), len(lignes), precedent):
            lignes.append(ligne)
    except _Broken as exc:
        return {"verdict": INDETERMINE, "lines": tuple(lignes), "why": str(exc)}
    lignes = tuple(lignes)
    _VERIFIED[str(chemin)] = (taille, empreinte, lignes)
    _TIPS[str(chemin)] = (taille, empreinte, len(lignes), lignes[-1]["sha"] if lignes else GENESIS)
    return {"verdict": INTACT, "lines": lignes, "why": ""}


class _Broken(Exception):
    """The first line that does not hold, and why: the verdict `INDETERMINE` says it."""


def _consumed(textes):
    """Each text of the list, let go from it as it is handed out (the text held once)."""
    for rang in range(len(textes)):
        texte, textes[rang] = textes[rang], None
        yield texte


def _verified(textes, numero, precedent):
    """THE CHECKS OF A CHAIN, ONE PLACE FOR `read` AND `fold`: each text parsed and checked, from line `numero` chained
    to `precedent`, handed out in order; `_Broken` at the first that does not hold."""
    for texte in textes:
        if not texte.endswith("\n"):
            raise _Broken(f"fin tronquée à la ligne {numero}")
        try:
            ligne = json.loads(texte)
        except ValueError as exc:
            raise _Broken(f"ligne {numero} illisible ({exc})") from None
        if not isinstance(ligne, dict) or any(c not in ligne for c in CHAIN):
            raise _Broken(f"ligne {numero} sans chaîne")
        if ligne["seq"] != numero or ligne["prev_sha256"] != precedent:
            raise _Broken(f"ligne {numero} ne se rattache pas à la précédente")
        if ligne["sha"] != _sha(ligne):
            raise _Broken(f"ligne {numero} : empreinte fausse")
        #: THE NEXT LINK IS TAKEN BEFORE THE LINE IS HANDED OUT (Codex adversarial review of 2889dfe6): a caller that
        #: changes the line it is given never chooses the digest the next line is checked against
        numero, precedent = numero + 1, ligne["sha"]
        yield ligne


#: `{chemin: (octets vérifiés, leur empreinte, leurs lignes comptées, l'empreinte de la dernière)}` — la fin d'un journal
#: INTACT, sans ses lignes : ce qu'un ajout demande
_TIPS: dict = {}
_CHUNK = 1 << 20


def _texts(fichier, empreinte):
    """The file's texts from where it stands, cut as `read` cuts them — `str.splitlines` on the decoded text: a cut at
    a byte `\\n` never splits a character, and `\\r\\n` ends with it —, each byte added to `empreinte`."""
    for brut in fichier:
        empreinte.update(brut)
        yield from brut.decode("utf-8", errors="replace").splitlines(keepends=True)


def _prefix(fichier, taille, empreinte) -> "bytes | None":
    """The digest of the file's first `taille` bytes, read by chunks into `empreinte`; None when it is shorter."""
    reste = taille
    while reste:
        bloc = fichier.read(min(reste, _CHUNK))
        if not bloc:
            return None
        empreinte.update(bloc)
        reste -= len(bloc)
    return empreinte.digest()


def fold(path, apply=None) -> dict:
    """THE JOURNAL READ AS A STREAM (2026-11-17: the paper pilot's journal, 160,000 lines and 43 MB, was held parsed —
    135 MiB of the minute's run and its 200 MB ceiling, through the whole render — though the pilot folds it once):
    `{"verdict", "count", "last", "why"}`, the chain's end without its lines. The checks and the verdicts are
    `read`'s; each line verified is handed to `apply`, in order, and none is kept.

    ABSENT IS NOT EMPTY, A BROKEN CHAIN IS UNDETERMINED, as `read` says them. An error of `apply` is raised only once
    the whole chain is verified: a journal that does not hold says so first, as a read before the fold would.

    Without `apply` (an append), the bytes of the last intact chain this process verified are recognised by their
    digest — read by chunks, never held whole — and only the lines after them are verified; the least change in them
    verifies everything again."""
    chemin = physical(path)
    if not chemin.is_file():
        return {"verdict": ABSENT, "count": 0, "last": GENESIS, "why": f"aucun fichier en {chemin}"}
    empreinte, numero, precedent, erreur = hashlib.sha256(), 0, GENESIS, None
    with chemin.open("rb") as fichier:
        deja = _TIPS.get(str(chemin)) if apply is None else None
        if deja is not None and _prefix(fichier, deja[0], empreinte) == deja[1]:
            numero, precedent = deja[2], deja[3]
        else:
            fichier.seek(0)
            empreinte = hashlib.sha256()
        try:
            for ligne in _verified(_texts(fichier, empreinte), numero, precedent):
                numero, precedent = numero + 1, ligne["sha"]
                if apply is not None and erreur is None:
                    try:
                        apply(ligne)
                    except Exception as exc:                # noqa: BLE001 — raised below, once the chain holds
                        erreur = exc
        except _Broken as exc:
            return {"verdict": INDETERMINE, "count": numero, "last": precedent, "why": str(exc)}
        taille = fichier.tell()
    _TIPS[str(chemin)] = (taille, empreinte.digest(), numero, precedent)
    if erreur is not None:
        raise erreur
    return {"verdict": INTACT, "count": numero, "last": precedent, "why": ""}


class Writer:
    """L'ÉCRIVAIN UNIQUE d'un journal, et son verrou.

    Le verrou est pris à la construction, **non bloquant**, et tenu
    OUVERT pendant toute la vie de l'écrivain. Non bloquant parce qu'une
    seconde instance doit **refuser de démarrer**, pas attendre son tour :
    une attente ferait croire à un démarrage lent là où il y a déjà un
    écrivain, et le second finirait par écrire.
    """

    def __init__(self, path):
        chemin = physical(path)
        if inside_a_git_tree(chemin):
            raise ExecutionRefusal(
                f"registre sous un arbre git ({chemin}) — il serait "
                f"committé, diffé, puis réécrit par un rebase")
        chemin.parent.mkdir(parents=True, exist_ok=True)
        self.path = chemin
        #: LE DESCRIPTEUR RESTE OUVERT : `flock` meurt avec lui, et le
        #: refermer après la prise rendrait le verrou à l'instant même.
        self._fd = os.open(chemin, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            os.close(self._fd)
            self._fd = None
            raise ExecutionRefusal(
                f"un écrivain tient déjà {chemin} ({exc.__class__.__name__}) "
                f"— une seconde instance ne démarre pas") from exc

    def append(self, body: dict) -> dict:
        """Ajoute une ligne chaînée, et la rend.

        L'ERREUR D'ÉCRITURE REMONTE, et rien ne continue derrière elle :
        aucune reprise, aucune seconde tentative, aucun état avancé. Un
        appelant qui voudrait réessayer le décide lui-même, en le sachant.

        ET UN ÉCRIVAIN FERMÉ N'ÉCRIT PLUS. Sans ce refus, il continuait
        d'ajouter après `close()` — verrou rendu, donc possiblement repris
        par un autre — et deux écrivains entrelaçaient leurs chaînes dans
        le même fichier. Le verrou ne protège que ce qui le consulte.
        """
        if self._fd is None:
            raise ExecutionRefusal(
                f"écrivain fermé sur {self.path} — il ne tient plus le "
                f"verrou, et un autre a pu le prendre")
        #: THE CHAIN'S END, NOT ITS LINES (2026-11-17): an append needs how many lines hold and the last one's digest
        etat = fold(self.path)
        if etat["verdict"] != INTACT:
            raise ExecutionRefusal(
                f"journal non intact ({etat['verdict']}) : {etat['why']} — "
                f"on n'ajoute pas à une chaîne qu'on ne sait pas lire")
        precedent = etat["last"]
        ligne = {**body, "seq": etat["count"], "prev_sha256": precedent}
        ligne["sha"] = _sha(ligne)
        write_durably(self.path, json.dumps(ligne, sort_keys=True,
                                            ensure_ascii=False) + "\n",
                      append=True)
        return ligne

    def close(self) -> None:
        """Rend le verrou en fermant le descripteur qui le porte."""
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
