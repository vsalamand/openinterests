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
    for rang in range(len(textes)):
        numero, texte = len(lignes), textes[rang]
        textes[rang] = None
        if not texte.endswith("\n"):
            return {"verdict": INDETERMINE, "lines": tuple(lignes),
                    "why": f"fin tronquée à la ligne {numero}"}
        try:
            ligne = json.loads(texte)
        except ValueError as exc:
            return {"verdict": INDETERMINE, "lines": tuple(lignes),
                    "why": f"ligne {numero} illisible ({exc})"}
        if not isinstance(ligne, dict) or any(c not in ligne for c in CHAIN):
            return {"verdict": INDETERMINE, "lines": tuple(lignes),
                    "why": f"ligne {numero} sans chaîne"}
        if ligne["seq"] != numero or ligne["prev_sha256"] != precedent:
            return {"verdict": INDETERMINE, "lines": tuple(lignes),
                    "why": f"ligne {numero} ne se rattache pas à la précédente"}
        if ligne["sha"] != _sha(ligne):
            return {"verdict": INDETERMINE, "lines": tuple(lignes),
                    "why": f"ligne {numero} : empreinte fausse"}
        lignes.append(ligne)
        precedent = ligne["sha"]
    lignes = tuple(lignes)
    _VERIFIED[str(chemin)] = (taille, empreinte, lignes)
    return {"verdict": INTACT, "lines": lignes, "why": ""}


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
        etat = read(self.path)
        if etat["verdict"] != INTACT:
            raise ExecutionRefusal(
                f"journal non intact ({etat['verdict']}) : {etat['why']} — "
                f"on n'ajoute pas à une chaîne qu'on ne sait pas lire")
        precedent = etat["lines"][-1]["sha"] if etat["lines"] else GENESIS
        ligne = {**body, "seq": len(etat["lines"]), "prev_sha256": precedent}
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
