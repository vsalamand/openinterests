"""TOUTE ATTENTE DE VERROU EST BORNÉE, ET ELLE FINIT PAR UN FAIT.

Les scènes de verrou des registres L4 lancent un second écrivain — dans un
autre processus, ou dans le même — et attendent qu'il soit REFUSÉ. Le
refus est immédiat : le verrou est pris en non bloquant.

Sous la mutation « le verrou attend son tour au lieu de refuser », le
second écrivain ATTEND. Mesuré le 2026-09-15 : sept scènes attendaient 30 s
chacune avant d'échouer, deux autres 60 s, et une scène en processus unique
attendait SANS BORNE. La suite portée dépassait alors 900 s, et deux
campagnes complètes se sont arrêtées INDÉTERMINÉES sur cette seule
mutation.

Ce module est la SEULE définition de ces attentes. Une borne recopiée dans
chaque fichier en ferait dix, qui divergeraient ; c'est exactement comme
cela que la dernière scène a été oubliée.

  REFUS_IMMEDIAT — ce qu'un refus normal a pour arriver : un démarrage de
                   processus sous la charge d'une campagne, largement.
  FIN_DE_COURSE  — ce qu'un second écrivain a pour finir quand il attend
                   LÉGITIMEMENT qu'un premier ait terminé.

Et chaque dépassement FINIT : le processus est tué, le fil est débloqué, et
la scène échoue en disant ce qui attendait. Aucun descendant ne survit à
une scène.
"""
from __future__ import annotations

import subprocess
import threading

import pytest

REFUS_IMMEDIAT = 10
FIN_DE_COURSE = 30


def attendre_borne(processus, *, borne=REFUS_IMMEDIAT) -> subprocess.CompletedProcess:
    """Attend un processus DÉJÀ lancé, au plus `borne` secondes.

    Au-delà, il est tué puis moissonné — il ne survit pas à la scène — et
    la scène échoue en le nommant.
    """
    try:
        sortie, erreur = processus.communicate(timeout=borne)
    except subprocess.TimeoutExpired:
        processus.kill()
        processus.communicate()
        pytest.fail(f"un processus n'a pas rendu la main en {borne} s — sous "
                    f"verrou, il ATTEND au lieu d'être refusé : "
                    f"{processus.args[1:2]}")
    return subprocess.CompletedProcess(processus.args, processus.returncode,
                                       sortie, erreur)


def attendre_tous_bornes(processus, *, borne=REFUS_IMMEDIAT) -> list:
    """Attend PLUSIEURS processus, chacun au plus `borne` secondes.

    Si une attente échoue, les suivants ne sont plus attendus — mais ils
    sont TUÉS et moissonnés quand même. Relevé en relecture : une boucle
    d'`attendre_borne` laissait vivre le second processus quand la première
    attente faisait échouer la scène.
    """
    fins = []
    try:
        for un in processus:
            fins.append(attendre_borne(un, borne=borne))
    finally:
        for un in processus:
            if un.poll() is None:
                un.kill()
                un.communicate()
    return fins


def lancer_borne(argv, *, borne=REFUS_IMMEDIAT) -> subprocess.CompletedProcess:
    """Lance `argv` et l'attend au plus `borne` secondes."""
    return attendre_borne(
        subprocess.Popen(argv, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True),
        borne=borne)


def construction_bornee(fabrique, liberer, *, borne=REFUS_IMMEDIAT):
    """Construit un second écrivain DANS CE PROCESSUS, au plus `borne` s.

    Rend l'exception que la construction a levée — c'est le refus attendu —
    ou `None` si elle a construit. Un fil qui attend encore n'est pas tué :
    on LIBÈRE le premier écrivain pour le débloquer, on referme ce qu'il a
    obtenu, et la scène échoue. Sans cela, un `flock` bloquant dans le
    processus de test suspendrait la suite entière, sans borne.
    """
    issue: dict = {}
    abandon = threading.Event()
    garde = threading.Lock()

    def essai():
        try:
            objet = fabrique()
        except BaseException as exc:            # noqa: BLE001
            issue["exception"] = exc
            return
        #: CONSTRUIT APRÈS L'ABANDON, PERSONNE NE L'ATTEND PLUS : le fil le
        #: referme lui-même. Relevé en relecture : sans cela, un fil débloqué
        #: tard gardait un écrivain — et son verrou — jusqu'à la fin du
        #: processus. Le verrou `garde` rend la décision atomique avec
        #: l'abandon, pour qu'aucun objet ne tombe entre les deux.
        with garde:
            tardif = abandon.is_set()
            if not tardif:
                issue["objet"] = objet
        if tardif:
            objet.close()

    fil = threading.Thread(target=essai, daemon=True)
    fil.start()
    fil.join(borne)
    if fil.is_alive():
        with garde:
            abandon.set()
            obtenu = issue.pop("objet", None)
        liberer()
        fil.join(borne)
        if obtenu is not None:
            obtenu.close()
        pytest.fail(f"la seconde construction n'a pas rendu la main en "
                    f"{borne} s — elle ATTEND le verrou au lieu de le refuser")
    if "objet" in issue:
        issue["objet"].close()
        return None
    return issue["exception"]
