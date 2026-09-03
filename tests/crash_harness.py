"""LA CAMPAGNE DE PANNES — tuer le processus à chaque écriture, et regarder
ce qui reste sur le disque.

POURQUOI CE HARNAIS EXISTE
--------------------------
Le défaut le plus grave de la livraison rejetée — la reprise du journal qui
détruit le journal — a été établi PAR LECTURE : « la reproduction
demanderait de tuer le processus à l'instant exact » (dossier de clôture
§3.1). Un défaut qu'aucun test ne tient est un défaut qui peut revenir sans
qu'une seule ligne rouge le dise.

Ici, tuer le processus à l'instant exact est le cas NORMAL. On compte les
opérations qui touchent réellement le disque et on tue à la n-ième, pour
tout n. La propriété se vérifie ensuite sur ce qui RESTE — jamais sur le
code, jamais sur un commentaire.

LA TRONCATURE COMPTE COMME UNE OPÉRATION, ET C'EST LE POINT QUI DÉCIDE
----------------------------------------------------------------------
`open(chemin, "w")` vide le fichier À L'OUVERTURE, avant le premier octet
écrit. Un harnais qui ne compterait que les `write` passerait exactement à
côté du seul instant où le journal n'existe plus nulle part. C'est cet
instant-là qu'il faut pouvoir viser.

ET IL Y A DEUX CHEMINS VERS CE MÊME INSTANT : `open(chemin, "w")` et
`os.open(..., O_TRUNC)`. N'en compter qu'un laisserait la campagne verte
sans avoir jamais tué le processus au point qu'elle annonce viser — un
harnais qui ment sur sa propre couverture.

LES `fsync` SONT ÉTIQUETÉS PAR CE QU'ILS RENDENT DURABLE
---------------------------------------------------------
Fichier ou répertoire : ce n'est pas la même garantie. `fsync` sur un
descripteur de fichier ne rend PAS durable l'entrée de répertoire qui
pointe vers un fichier neuf. Distinguer les deux dans le journal
d'opérations est ce qui permet à un test d'exiger la seconde.

`SimulatedCrash` HÉRITE DE `BaseException`
-------------------------------------------
Un processus mort ne se rattrape pas. Si la panne héritait d'`Exception`,
n'importe quel `except Exception` du code sous test l'avalerait et la
campagne rendrait des verts sans avoir rien tué — la forme de défaut que ce
projet paie en boucle, reproduite dans l'outil censé la trouver.

CE QUE LE HARNAIS NE PROUVE PAS
--------------------------------
Il modèle la mort du processus, pas la perte d'alimentation : les octets
déjà remis au noyau sont supposés atteindre le disque. C'est le modèle
FAVORABLE au code testé — une implémentation qui échoue ici échoue a
fortiori sous une panne plus dure.
"""
from __future__ import annotations

import builtins
import contextlib
import io
import os
from pathlib import Path


class SimulatedCrash(BaseException):
    """Le processus meurt ici. Voir l'en-tête pour le choix de la base."""


def _resolve(path) -> "str | None":
    if isinstance(path, int):
        return None
    try:
        return str(Path(os.fsdecode(path)).resolve())
    except (TypeError, ValueError, OSError):
        return None


class _Killer:
    """Compte les opérations durables et tue à la (budget + 1)-ième.

    Seules celles qui visent un chemin sous `root` comptent : la campagne
    ne doit pas tuer pytest en train d'écrire son propre cache.
    """

    def __init__(self, budget: int, root):
        self.budget = budget
        self.root = str(Path(root).resolve())
        self.ops = 0
        self.log: list = []
        self.fds: set = set()
        self.dir_fds: set = set()
        self.crashed = False

    def under(self, path) -> bool:
        r = _resolve(path)
        return bool(r) and (r == self.root or r.startswith(self.root + os.sep))

    def tick(self, what: str) -> None:
        self.ops += 1
        self.log.append(what)
        if self.ops > self.budget:
            self.crashed = True
            raise SimulatedCrash(f"panne à l'opération {self.ops} ({what})")


class _CountedFile:
    """Fichier réel dont les écritures passent par le compteur."""

    def __init__(self, fh, killer):
        self._fh = fh
        self._killer = killer

    def write(self, data):
        self._killer.tick("write")
        return self._fh.write(data)

    def writelines(self, lines):
        self._killer.tick("writelines")
        return self._fh.writelines(lines)

    def truncate(self, *a):
        self._killer.tick("truncate")
        return self._fh.truncate(*a)

    def __enter__(self):
        self._fh.__enter__()
        return self

    def __exit__(self, *exc):
        return self._fh.__exit__(*exc)

    def __iter__(self):
        return iter(self._fh)

    def __getattr__(self, name):
        return getattr(self._fh, name)


#: Modes qui remplacent le contenu à l'ouverture. `a` (ajout) n'en est pas.
def _truncates(mode: str) -> bool:
    return ("w" in mode or "x" in mode) and "a" not in mode


@contextlib.contextmanager
def crash_after(budget: int, root):
    """Laisse passer `budget` opérations durables sous `root`, puis tue."""
    killer = _Killer(budget, root)
    real_open, real_io_open = builtins.open, io.open
    real_osopen, real_fsync = os.open, os.fsync
    real_replace, real_rename = os.replace, os.rename
    real_remove, real_unlink = os.remove, os.unlink

    def opener(file, mode="r", *a, **kw):
        watched = killer.under(file)
        if watched and _truncates(mode):
            # Le compteur passe AVANT l'ouverture : une panne ici laisse le
            # fichier intact, ce qui est le vrai comportement d'un processus
            # mort une instruction plus tôt.
            killer.tick(f"open({mode}) troncature")
        fh = real_open(file, mode, *a, **kw)
        if not watched:
            return fh
        try:
            killer.fds.add(fh.fileno())
        except (AttributeError, OSError, io.UnsupportedOperation):
            pass
        return _CountedFile(fh, killer)

    def os_opener(path, flags, *a, **kw):
        watched = killer.under(path)
        if watched and flags & getattr(os, "O_TRUNC", 0):
            # Le second chemin vers la troncature, compté comme le premier
            # et AVANT l'ouverture : une panne ici laisse le fichier intact.
            killer.tick("os.open(O_TRUNC) troncature")
        was_dir = watched and os.path.isdir(os.fsdecode(path))
        fd = real_osopen(path, flags, *a, **kw)
        if watched:
            (killer.dir_fds if was_dir else killer.fds).add(fd)
        return fd

    def fsync(fd):
        if fd in killer.dir_fds:
            killer.tick("fsync(répertoire)")
        elif fd in killer.fds:
            killer.tick("fsync(fichier)")
        return real_fsync(fd)

    def moved(name, real):
        def go(src, dst, *a, **kw):
            if killer.under(src) or killer.under(dst):
                killer.tick(name)
            return real(src, dst, *a, **kw)
        return go

    def removed(name, real):
        def go(path, *a, **kw):
            if killer.under(path):
                killer.tick(name)
            return real(path, *a, **kw)
        return go

    builtins.open = io.open = opener
    os.open, os.fsync = os_opener, fsync
    os.replace = moved("replace", real_replace)
    os.rename = moved("rename", real_rename)
    os.remove = removed("remove", real_remove)
    os.unlink = removed("unlink", real_unlink)
    try:
        yield killer
    finally:
        builtins.open, io.open = real_open, real_io_open
        os.open, os.fsync = real_osopen, real_fsync
        os.replace, os.rename = real_replace, real_rename
        os.remove, os.unlink = real_remove, real_unlink


def every_crash_point(prepare, act, *, limit: int = 200,
                      min_points: int = 2) -> list:
    """Rejoue `prepare()` puis `act(dir)` en tuant à chaque point.

    `prepare()` rend un répertoire de travail neuf ; `act(dir)` fait le
    travail à éprouver. Rend `[(n, dir, crashed)]`, un tuple par point de
    panne, le dernier étant l'exécution complète.

    La campagne s'arrête au premier `n` où l'action termine : au-delà, on
    rejouerait indéfiniment la même exécution sans panne.

    UNE CAMPAGNE QUI N'A TUÉ PERSONNE ÉCHOUE ICI, ET PAS CHEZ L'APPELANT.
    Sans ce refus, une action qui ne touche pas le disque rend un seul
    point, la boucle de l'appelant ne s'exécute qu'une fois sans panne, et
    le test passe en n'ayant rien vérifié. La garde a déjà été oubliée une
    fois dans un appelant de ce fichier : sa place est donc ici, où on ne
    peut pas l'oublier.
    """
    out = []
    for n in range(limit + 1):
        work = prepare()
        crashed = True
        with crash_after(n, root=work):
            try:
                act(work)
                crashed = False
            except SimulatedCrash:
                pass
        out.append((n, work, crashed))
        if not crashed:
            assert len(out) >= min_points, (
                f"la campagne n'a exercé que {len(out)} point(s) de panne : "
                "l'action ne touche pas le disque sous `root`, et une boucle "
                "sur ce résultat ne vérifierait rien tout en passant")
            return out
    raise AssertionError(
        f"l'action n'a jamais terminé en {limit} points de panne — le "
        "harnais compterait des opérations qui ne sont pas les siennes")
