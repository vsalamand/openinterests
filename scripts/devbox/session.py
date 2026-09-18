#!/usr/bin/env python3
"""LE REGISTRE D'UNE SESSION SCALEWAY — plusieurs campagnes, une unité.

Scaleway facture chaque ressource à l'heure ENTAMÉE. Une instance par
campagne coûtait une unité par campagne : quatre instances le 2026-09-17
pour environ deux heures de calcul réel. L'unité économique devient la
SESSION : une machine, plusieurs campagnes séquentielles et isolées, une
expiration posée dès la création et que rien ne prolonge en silence.

Ce fichier ne parle À PERSONNE : ni réseau, ni Scaleway, ni horloge
implicite — chaque décision reçoit `maintenant`. Le shell appelle ses
verbes ; les tests appellent ses fonctions. Un programme qui décide et qui
appelle en même temps ne se prouve qu'en créant des machines.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import sys
import tempfile
import time

#: LA POLITIQUE DE DURÉE (mandat Vincent 2026-09-17) : viser une
#: destruction vers 50-55 min après le début de facturation, marge de
#: balayeur comprise. Au-delà, une seconde unité est due — elle se compte,
#: elle ne se masque pas.
BAIL_DEFAUT_MIN = 55
MARGE_NETTOYAGE_S = 5 * 60
PROLONGATION_MAX_MIN = 60

#: LA BORNE D'ORPHELIN : au-delà, un verrou dont le battement s'est figé
#: désigne un propriétaire disparu. Le balayeur porte la même valeur ; il ne
#: peut pas importer ce fichier (il tourne seul dans un job Scaleway) ;
#: `test_les_bornes_sont_ecrites_une_seule_fois` tient les deux égales.
ORPHELIN_S = 20 * 60

class Refus(Exception):
    """La session refuse : la raison est dans le message."""


@contextlib.contextmanager
def exclusif(chemin: str):
    """LE CYCLE LIRE-MUTER-ÉCRIRE TIENT SOUS UN SEUL VERROU.

    Le battement et la fin de campagne écrivent le même fichier depuis deux
    processus : sans verrou, le second repart d'un état déjà périmé et
    écrase le premier — une campagne terminée redevenait en cours (constat
    du gate). Le noyau relâche ce verrou à la mort du processus, donc une
    interruption ne le laisse jamais pris.
    """
    with open(chemin + ".verrou", "a+") as verrou:
        fcntl.flock(verrou, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(verrou, fcntl.LOCK_UN)


def enregistrer(s: dict, chemin: str) -> None:
    """ÉCRITURE ATOMIQUE : un arrêt brutal ne laisse pas un registre
    tronqué — il laisse la version précédente, entière."""
    dossier = os.path.dirname(chemin) or "."
    with tempfile.NamedTemporaryFile("w", dir=dossier, delete=False,
                                     encoding="utf-8") as sortie:
        json.dump(s, sortie, indent=1, sort_keys=True)
        sortie.flush()
        os.fsync(sortie.fileno())
    os.replace(sortie.name, chemin)


def ouvrir(serveur, ip, volume, bail_s, maintenant) -> dict:
    """La session, dès la création des ressources. Une création PARTIELLE
    n'est jamais active : elle naît en nettoyage, avec ce qui existe."""
    # `null` n'est pas un identifiant : une sortie `jq` non filtrée l'a déjà
    # fait passer pour une IP, et la session naissait active sur du vide.
    serveur, ip, volume = ((None if v in (None, "", "null") else v)
                           for v in (serveur, ip, volume))
    complete = all((serveur, ip, volume))
    return {"id": f"oi-dev-{int(maintenant)}",
            "ressources": {"serveur": serveur, "ip": ip, "volume": volume},
            "debut_facturation": int(maintenant),
            "expire_a": int(maintenant) + int(bail_s),
            "etat": "active" if complete else "nettoyage",
            "campagnes": [], "compteur": 0, "verrou": None,
            "prolongations": [], "fin": None}


def a_nettoyer(s: dict) -> list:
    """Ce qui existe et doit être supprimé — une création partielle ou une
    panne pendant la suppression laisse toujours quelque chose de facturé."""
    return [(nom, ident) for nom, ident in s["ressources"].items() if ident]


def admet(s: dict, duree_s, maintenant) -> tuple:
    """La fenêtre restante couvre-t-elle la campagne ET son nettoyage ?"""
    if s["etat"] != "active":
        return False, f"session {s['etat']} : aucune campagne admise"
    if s["verrou"]:
        return False, f"campagne {s['verrou']['campagne']} en cours"
    reste = s["expire_a"] - int(maintenant)
    besoin = int(duree_s) + MARGE_NETTOYAGE_S
    if reste < besoin:
        return False, (f"{reste // 60} min avant l'expiration pour "
                       f"{besoin // 60} min nécessaires — fermer la session "
                       "ou en ouvrir une neuve")
    return True, f"{reste // 60} min restantes"


def demarrer(s: dict, campagne, duree_s, maintenant) -> dict:
    ok, motif = admet(s, duree_s, maintenant)
    if not ok:
        raise Refus(motif)
    s["verrou"] = {"campagne": campagne, "depuis": int(maintenant),
                   "battement": int(maintenant)}
    s["campagnes"].append({"id": campagne, "debut": int(maintenant),
                           "fin": None, "issue": None})
    s["compteur"] += 1
    return s


def battre(s: dict, maintenant) -> dict:
    if not s["verrou"]:
        raise Refus("aucune campagne en cours : rien à battre")
    s["verrou"]["battement"] = int(maintenant)
    return s


def terminer(s: dict, issue, maintenant) -> dict:
    if not s["verrou"]:
        raise Refus("aucune campagne en cours")
    s["campagnes"][-1].update(fin=int(maintenant), issue=issue)
    s["verrou"] = None
    return s


def prolonger(s: dict, minutes, motif, maintenant) -> dict:
    """Bornée, enregistrée, comptée. Une extension silencieuse rendrait
    l'expiration décorative."""
    if not 0 < int(minutes) <= PROLONGATION_MAX_MIN:
        raise Refus(f"prolongation de {minutes} min hors de "
                    f"]0, {PROLONGATION_MAX_MIN}]")
    if not motif:
        raise Refus("une prolongation sans motif n'est pas comptable")
    s["expire_a"] += int(minutes) * 60
    s["prolongations"].append({"minutes": int(minutes), "motif": motif,
                               "a": int(maintenant)})
    return s


def fermer(s: dict, maintenant) -> dict:
    """Clore, c'est aussi solder un verrou dont le détenteur est mort : le
    refuser laissait une session verrouillée sans ressource, donc sans
    autre issue qu'un `up` qui effaçait son histoire."""
    if s["verrou"]:
        terminer(s, "abandonnee", maintenant)
    s["etat"] = "inactive"
    s["fin"] = int(maintenant)
    return s


def _principal(argv) -> int:
    """`session.py <verbe> <fichier> [clef=valeur…]` — sans analyseur
    d'arguments : un contrôle redirigeable est un contrôle contournable."""
    verbe, chemin, *reste = argv
    champs = dict(a.split("=", 1) for a in reste)
    maintenant = float(champs.get("maintenant", time.time()))
    if verbe == "defaut":       # ne lit rien : ni fichier, ni verrou
        print(BAIL_DEFAUT_MIN)
        return 0
    with exclusif(chemin):
        return _sous_verrou(verbe, chemin, champs, maintenant)


def _sous_verrou(verbe, chemin, champs, maintenant) -> int:
    try:
        with open(chemin, encoding="utf-8") as fichier:
            s = json.load(fichier)
    except OSError:
        s = None
    try:
        if verbe == "ouvrir":
            if s and s["etat"] != "inactive":   # le shell refuse aussi : défense en profondeur
                raise Refus(f"session {s['etat']} : `fermer` d'abord — seule une session inactive s'écrase")
            s = ouvrir(champs.get("serveur"), champs.get("ip"),
                       champs.get("volume"),
                       float(champs.get("bail_min", BAIL_DEFAUT_MIN)) * 60,
                       maintenant)
        elif verbe == "admettre":
            ok, motif = admet(s, float(champs["duree_min"]) * 60, maintenant)
            print(motif)
            return 0 if ok else 1
        elif verbe == "demarrer":
            demarrer(s, champs["campagne"], float(champs["duree_min"]) * 60,
                     maintenant)
        elif verbe == "battre":
            battre(s, maintenant)
        elif verbe == "terminer":
            terminer(s, champs.get("issue", "inconnue"), maintenant)
        elif verbe == "prolonger":
            prolonger(s, int(champs["minutes"]), champs.get("motif", ""),
                      maintenant)
        elif verbe == "fermer":
            fermer(s, maintenant)
        elif verbe == "nettoyer":
            # L'ÉTAT `nettoyage` EST CONSOMMÉ ICI : ce que `close` doit
            # supprimer, nommé une ressource par ligne. Un état produit et
            # jamais consommé n'est pas une garantie (constat du gate).
            for nom, ident in (a_nettoyer(s) if s["etat"] == "nettoyage"
                               else []):
                print(nom, ident)
            return 0
        elif verbe in ("etat", "expire"):
            print(s["etat" if verbe == "etat" else "expire_a"])
            return 0
        else:
            print(f"session: verbe inconnu {verbe!r}", file=sys.stderr)
            return 2
    except (Refus, KeyError, TypeError) as refus:
        print(f"session: {refus}", file=sys.stderr)
        return 1
    enregistrer(s, chemin)
    return 0


if __name__ == "__main__":
    raise SystemExit(_principal(sys.argv[1:]))
