"""LES PANNES D'UNE SESSION — et ce qu'elles doivent laisser derrière.

Un échec qui passe pour un succès est la classe de défaut payée deux fois :
registre écrasé, battement muet, nettoyage jamais consommé, verrou avalé.
Chaque panne est PROVOQUÉE par une couture explicite (`OI_DEV_LEDGER`,
doublures `scw` et `ssh`) ; ce qui est jugé est l'état DURABLE qu'elle
laisse. Aucune temporisation ne sert d'oracle : les scènes concurrentes
sont ordonnées par des signaux de fichiers.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import time

import pytest

from tests.devbox_double import (DEVBOX, MIN, T0, _journal, _module, mac, oi,
                                  session)  # noqa: F401 — `mac` est une fixture


def test_un_echec_du_registre_arrete_la_boucle_de_battement(mac, monkeypatch):
    """DÉFAUT 2 de #514. `LEDGER battre` échouait sans sortir de la boucle
    ni laisser de trace : la machine continuait, non protégée, jusqu'à ce
    que le balayeur la supprime vingt minutes plus tard."""
    assert oi("up", "55").returncode == 0
    faux = mac / "bin" / "faux-ledger"
    faux.write_text("#!/bin/sh\n"
                    '[ "$1" != battre ] || exit 1\n'
                    f'exec python3 {DEVBOX / "session.py"} "$@"\n')
    faux.chmod(0o755)
    monkeypatch.setenv("OI_DEV_LEDGER", str(faux))
    monkeypatch.setenv("OI_DEV_BATTEMENT", "0")
    monkeypatch.setenv("OI_SYNC", str(mac / "sync"))
    fait = oi("campagne", "c1", "--", "faire-le-travail")
    assert fait.returncode != 0 and "battement" in fait.stderr, fait.stderr
    assert (mac / "state" / "battement").read_text().strip()
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["campagnes"][-1]["issue"] == "battement-perdu"


def test_un_verrou_non_leve_est_une_issue_et_non_un_silence(mac, monkeypatch):
    """DÉFAUT 4 de #514. `etiquettes || true` avalait l'échec de la levée :
    la machine gardait un verrou que personne ne savait périmé."""
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("FAKE_UPDATE_AFTER", "1")     # la levée échoue
    monkeypatch.setenv("OI_SYNC", str(mac / "sync"))
    monkeypatch.setenv("OI_DEV_BATTEMENT", "3600")   # aucun battement ici
    monkeypatch.setenv("OI_LIBERE", str(mac / "state" / "session.json"))
    fait = oi("campagne", "c1", "--", "faire-le-travail")
    assert fait.returncode != 0 and "verrou-non-leve" in fait.stderr, fait.stderr
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["campagnes"][-1]["issue"] == "verrou-non-leve"
    assert etat["verrou"] is None


def test_close_consomme_l_etat_de_nettoyage_d_une_creation_partielle(mac):
    """DÉFAUT 3 de #514. L'état `nettoyage` était produit par le registre
    et consommé par personne : la preuve vivait dans un test, pas dans la
    commande."""
    etat = mac / "state"
    (etat / "session.json").write_text(json.dumps(session.ouvrir(
        serveur="srv-1", ip=None, volume=None, bail_s=55 * MIN,
        maintenant=T0)), encoding="utf-8")
    (etat / "id").write_text("srv-1\n")
    fait = oi("close")
    assert fait.returncode == 0, fait.stderr
    scw = _journal(mac, "scw.log")
    assert "instance server terminate srv-1" in scw
    assert "project empty" in fait.stdout
    final = json.loads((etat / "session.json").read_text())
    assert final["etat"] == "inactive" and final["fin"]


# --- aucun faux succès : toute écriture du registre est gardée --------------
# (constats du gate sur #520, corrigés en MOTIF : un appel au registre dont
# l'échec ne tue pas la commande fabrique un succès de façade)

def _ledger_qui_refuse(mac, verbe):
    faux = mac / "bin" / "faux-ledger"
    faux.write_text("#!/bin/sh\n"
                    f'[ "$1" != {verbe} ] || exit 1\n'
                    f'exec python3 {DEVBOX / "session.py"} "$@"\n')
    faux.chmod(0o755)
    return str(faux)


def test_up_refuse_et_ne_laisse_aucune_ressource_si_le_registre_echoue(
        mac, monkeypatch):
    """Un serveur créé dont la session n'est pas enregistrée serait une
    ressource sans état récupérable : la machine est supprimée."""
    monkeypatch.setenv("OI_DEV_LEDGER", _ledger_qui_refuse(mac, "ouvrir"))
    fait = oi("up", "55")
    assert fait.returncode != 0 and "registre" in fait.stderr, fait.stderr
    scw = _journal(mac, "scw.log")
    assert "instance server terminate" in scw, "ressource orpheline laissée"
    assert not (mac / "state" / "session.json").exists()


def test_up_dit_l_etat_reel_de_la_session(mac, monkeypatch):
    """La session née `nettoyage` (volume introuvable) refusera toute
    campagne : le dire au moment du `up`, pas à la première campagne."""
    monkeypatch.setenv("FAKE_SANS_VOLUME", "1")
    fait = oi("up", "55")
    assert fait.returncode != 0, fait.stdout
    assert "nettoyage" in (fait.stdout + fait.stderr), fait.stderr
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["etat"] == "nettoyage" and etat["ressources"]["serveur"]


@pytest.mark.parametrize("verbe", ["demarrer", "terminer", "expire",
                                   "nettoyer", "fermer"])
def test_aucune_ecriture_du_registre_ne_passe_inapercue(mac, monkeypatch,
                                                        verbe):
    """Chaque verbe que la commande appelle, écriture ou lecture décisive :
    refusé, il fait échouer la commande et nomme le registre."""
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("OI_DEV_LEDGER", _ledger_qui_refuse(mac, verbe))
    fait = (oi("close") if verbe in ("fermer", "nettoyer")
            else oi("campagne", "c1", "--", "faire-le-travail"))
    assert fait.returncode != 0, fait.stdout
    assert "registre" in fait.stderr, fait.stderr
    # L'EFFET DURABLE, pas le seul message : rien n'a démarré sans registre,
    # rien n'a été supprimé sans lui, et un refus de clore laisse le verrou.
    etat = json.loads((mac / "state" / "session.json").read_text())
    if verbe in ("demarrer", "expire"):
        assert "git clone" not in _journal(mac, "ssh.log")
        assert etat["verrou"] is None
    if verbe == "terminer":
        assert etat["verrou"] and etat["campagnes"][-1]["fin"] is None
    if verbe in ("nettoyer", "fermer"):
        assert "terminate" not in _journal(mac, "scw.log") or verbe == "fermer"
        assert etat["etat"] == "active"


def test_les_deux_causes_sont_conservees(mac, monkeypatch):
    """Une campagne qui échoue ET un battement perdu : le rapport porte les
    DEUX. Écraser l'un par l'autre masquerait la vraie cause."""
    monkeypatch.setenv("OI_DEV_BATTEMENT", "0")
    monkeypatch.setenv("OI_SYNC", str(mac / "sync"))
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("FAKE_UPDATE_AFTER", "1")   # le battement échoue
    monkeypatch.setenv("FAKE_SSH_ECHEC", "1")      # la campagne échoue
    fait = oi("campagne", "c1", "--", "faire-le-travail")
    assert fait.returncode != 0
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["campagnes"][-1]["issue"] == \
        "echec+battement-perdu+verrou-non-leve", etat
    assert etat["campagnes"][-1]["issue"].startswith("echec"), \
        "la cause produit a été masquée par la panne d'infrastructure"


# --- ce qu'un outil en panne ne doit JAMAIS faire dire -----------------------
# (arbitre adverse, 2026-09-18 : une fonction appelée dans une liste `&&`
# tourne avec `set -e` inhibé, donc un `scw` en panne rendait « projet vide »)

@pytest.mark.parametrize("verbe", ["down", "close", "inventory"])
def test_un_inventaire_inverifiable_n_est_jamais_un_projet_vide(
        mac, monkeypatch, verbe):
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("FAKE_SCW_PANNE", "1")
    fait = oi(verbe)
    assert fait.returncode != 0, fait.stdout
    assert "project empty" not in fait.stdout
    assert "invérifiable" in (fait.stdout + fait.stderr), fait.stderr
    assert not (mac / "state" / "deleted").exists(), "suppression affirmée"


def test_aucune_machine_n_est_creee_sur_un_inventaire_inverifiable(
        mac, monkeypatch):
    monkeypatch.setenv("FAKE_SCW_PANNE", "1")
    fait = oi("up", "55")
    assert fait.returncode != 0 and "invérifiable" in fait.stderr, fait.stderr
    assert "server create" not in _journal(mac, "scw.log")


def test_une_image_residuelle_empeche_de_conclure_au_projet_vide(mac):
    """Le balayeur supprime les images et la doc les dit facturées : ce que
    l'inventaire ne voit pas, personne ne le voit."""
    assert oi("up", "55").returncode == 0
    (mac / "scaleway" / "images").write_text("img-1\n")
    fait = oi("close")
    assert fait.returncode != 0, fait.stdout
    assert "project empty" not in fait.stdout
    assert "instance image: img-1" in fait.stdout


def test_une_expiration_illisible_n_ecrit_aucune_etiquette(mac, monkeypatch):
    """Un `expires=` vide posé sur la machine, c'est le bail de secours du
    balayeur — 90 minutes au lieu de 55 : une PROLONGATION SILENCIEUSE."""
    assert oi("up", "55").returncode == 0
    assert oi("campagne", "c1", "--", "faire-le-travail").returncode == 0
    etiquettes = (mac / "scaleway" / "etiquettes").read_text()
    assert re.search(r"expires=\d+(\s|$)", etiquettes), etiquettes
    monkeypatch.setenv("OI_DEV_LEDGER", _ledger_qui_refuse(mac, "expire"))
    fait = oi("campagne", "c2", "--", "faire-le-travail")
    assert fait.returncode != 0 and "expiration" in fait.stderr, fait.stderr
    assert (mac / "scaleway" / "etiquettes").read_text() == etiquettes, \
        "une étiquette a été posée sans bail lisible"


def test_une_ip_absente_donne_une_session_en_nettoyage(mac, monkeypatch):
    """`jq` imprimait la chaîne `null` : la session naissait active sur une
    machine injoignable, et l'échec se découvrait à la première campagne."""
    monkeypatch.setenv("FAKE_SANS_IP", "1")
    fait = oi("up", "55")
    assert fait.returncode != 0 and "nettoyage" in (fait.stdout + fait.stderr)
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["ressources"]["ip"] is None and etat["etat"] == "nettoyage"


def test_un_registre_refuse_a_l_ouverture_nomme_ce_qui_reste(mac, monkeypatch):
    """Si la suppression échoue aussi, l'opérateur doit lire quoi supprimer
    — un `die` redirigé vers /dev/null ne disait ni la cause ni le serveur."""
    monkeypatch.setenv("OI_DEV_LEDGER", _ledger_qui_refuse(mac, "ouvrir"))
    monkeypatch.setenv("FAKE_STUCK", "1")
    fait = oi("up", "55")
    assert fait.returncode != 0
    assert "registre" in fait.stderr and "srv-1" in fait.stderr, fait.stderr
    assert (mac / "state" / "id").read_text().strip() == "srv-1"


@pytest.mark.parametrize("nom", ["", "c 1", "../ailleurs", "c;rm"])
def test_un_nom_de_campagne_invalide_est_refuse(mac, nom):
    """Le nom voyage dans un `rm -rf` distant : il est un identifiant."""
    assert oi("up", "55").returncode == 0
    fait = oi("campagne", nom, "--", "faire-le-travail")
    assert fait.returncode != 0 and "invalide" in fait.stderr, fait.stderr
    assert "git clone" not in _journal(mac, "ssh.log")


@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_une_interruption_relache_le_verrou_et_tue_le_battement(mac,
                                                                monkeypatch,
                                                                sig):
    """Objection de l'arbitre : un Ctrl-C laissait le registre verrouillé et
    un battement immortel qui re-posait le verrou d'une campagne morte.
    SCÈNE ORDONNÉE PAR DES FAITS : on attend le signal de démarrage écrit
    par la fausse campagne, puis on interrompt, puis on joint."""
    monkeypatch.setenv("OI_SYNC", str(mac / "sync"))
    monkeypatch.setenv("OI_DEV_BATTEMENT", "0")
    assert oi("up", "55").returncode == 0
    fils = subprocess.Popen(
        ["bash", str(DEVBOX / "oi-dev.sh"), "campagne", "c1", "--",
         "faire-le-travail"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, start_new_session=True)
    demarree = mac / "sync.demarree"
    limite = time.monotonic() + 60          # une borne d'ÉCHEC, pas un oracle
    while not demarree.exists() and fils.poll() is None:
        assert time.monotonic() < limite, "la campagne n'a jamais démarré"
    assert demarree.exists(), fils.communicate()
    os.killpg(fils.pid, sig)
    fils.communicate(timeout=60)
    assert fils.returncode != 0
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["verrou"] is None, "registre laissé verrouillé"
    assert etat["campagnes"][-1]["issue"] == "interrompue"
    assert "campagne=" not in (mac / "scaleway" / "etiquettes").read_text()
    assert subprocess.run(["pgrep", "-g", str(fils.pid)],
                          capture_output=True).returncode != 0, "battement survivant"


# --- les objections restées ouvertes après le second NO-GO ------------------
# (chacune juge un état DURABLE : registre relu, appels émis, fichiers laissés)

def test_un_expire_refuse_a_la_pose_laisse_la_session_admissible(mac,
                                                                monkeypatch):
    """`expire` refusé à la pose : rien ne démarre, le registre est relâché,
    la campagne SUIVANTE est admise."""
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("OI_DEV_LEDGER", _ledger_qui_refuse(mac, "expire"))
    fait = oi("campagne", "c1", "--", "faire-le-travail")
    assert fait.returncode != 0 and "registre" in fait.stderr, fait.stderr
    assert "git clone" not in _journal(mac, "ssh.log")
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["verrou"] is None
    assert etat["campagnes"][-1]["issue"] == "verrou-non-pose"
    monkeypatch.delenv("OI_DEV_LEDGER")
    suite = oi("campagne", "c2", "--", "faire-le-travail")
    assert suite.returncode == 0, suite.stderr


def test_un_expire_refuse_apres_le_demarrage_est_un_battement_perdu(
        mac, monkeypatch):
    """`expire` refusé après la première pose : le battement ne se pose
    plus, la panne est ÉCRITE, la campagne la porte."""
    faux = mac / "bin" / "faux-ledger"
    faux.write_text("#!/bin/sh\n"
                    '[ "$1" != expire ] || [ ! -f "$OI_ETAT/pose" ] || exit 1\n'
                    f'exec python3 {DEVBOX / "session.py"} "$@"\n')
    faux.chmod(0o755)
    monkeypatch.setenv("OI_DEV_BATTEMENT", "0")
    monkeypatch.setenv("OI_SYNC", str(mac / "sync"))
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("OI_DEV_LEDGER", str(faux))
    fait = oi("campagne", "c1", "--", "faire-le-travail")
    assert (mac / "sync.demarree").exists(), "la campagne n'a pas démarré"
    assert fait.returncode != 0 and "battement" in fait.stderr, fait.stderr
    assert "étiquette" in (mac / "state" / "battement").read_text()
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert "battement-perdu" in etat["campagnes"][-1]["issue"], etat


def test_close_ne_supprime_rien_sans_savoir_quoi_nettoyer(mac, monkeypatch):
    """`nettoyer` refusé : `close` s'arrête AVANT toute suppression."""
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("OI_DEV_LEDGER", _ledger_qui_refuse(mac, "nettoyer"))
    fait = oi("close")
    assert fait.returncode != 0 and "registre" in fait.stderr, fait.stderr
    assert "terminate" not in _journal(mac, "scw.log")
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["etat"] == "active"


def test_close_solde_un_verrou_dont_le_detenteur_est_mort(mac):
    """Un `kill -9` pendant une campagne laisse le registre verrouillé :
    `close` clôt quand même, histoire conservée, issue `abandonnee`."""
    assert oi("up", "55").returncode == 0
    chemin = mac / "state" / "session.json"
    s = json.loads(chemin.read_text())
    session.demarrer(s, "c1", 18 * MIN, T0 + 60)
    chemin.write_text(json.dumps(s), encoding="utf-8")
    fait = oi("close")
    assert fait.returncode == 0, fait.stderr
    assert "project empty" in fait.stdout
    final = json.loads(chemin.read_text())
    assert final["etat"] == "inactive" and final["verrou"] is None
    assert [c["id"] for c in final["campagnes"]] == ["c1"]
    assert final["campagnes"][-1]["issue"] == "abandonnee"
    assert final["campagnes"][-1]["fin"]


def test_up_refuse_d_ecraser_une_session_encore_ouverte(mac):
    """`ouvrir` écrasait l'histoire d'une session vivante — campagne
    interrompue comprise. Le refus nomme le geste attendu : `close`."""
    assert oi("up", "55").returncode == 0
    avant = (mac / "state" / "session.json").read_text()
    fait = oi("up", "55")
    assert fait.returncode != 0 and "close" in fait.stderr, fait.stderr
    assert (mac / "state" / "session.json").read_text() == avant
    assert _journal(mac, "scw.log").count("instance server create") == 1


def test_up_sans_duree_ne_pose_aucun_verrou_dans_le_repertoire_courant(mac):
    """`LEDGER defaut -` ne lit rien : ni fichier, ni verrou — aucun
    `-.verrou` là où la commande est lancée."""
    fait = oi("up", cwd=str(mac))
    assert fait.returncode == 0, fait.stderr
    assert not list(mac.glob("*.verrou")), list(mac.iterdir())
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert (etat["expire_a"] - etat["debut_facturation"]
            == session.BAIL_DEFAUT_MIN * MIN)


# --- une ressource DÉJÀ absente n'est pas un échec (usage réel, 2026-09-18) ---
#
# Une machine injoignable, son bail échu, le balayeur qui la supprime : le
# `terminate` suivant porte sur un serveur qui n'existe plus. Compté comme
# un échec, il verrouillait tout — `close` refusait, donc le registre
# restait `active`, donc `up` refusait, et `OI_DEV_NO_REUSE=1` n'ouvrait
# aucune porte de sortie. L'outil était bloqué alors que RIEN n'était
# facturé : les six espèces étaient vides.

def test_un_serveur_deja_absent_est_une_suppression_reussie(mac, monkeypatch):
    assert oi("up", "55").returncode == 0
    for espece in ("serveurs", "ips", "volumes"):        # le balayeur a
        (mac / "scaleway" / espece).write_text("")       # tout emporté
    monkeypatch.setenv("FAKE_TERMINATE_ABSENT", "1")
    fait = oi("down")
    assert fait.returncode == 0, fait.stderr
    assert "project empty" in fait.stdout
    assert (mac / "state" / "deleted").read_text().strip()


def test_close_clot_le_registre_quand_la_ressource_a_disparu(mac, monkeypatch):
    """LE CAS QUI A VERROUILLÉ L'OUTIL : `close` est précisément le geste
    qui DOIT réussir quand la machine n'est plus là."""
    assert oi("up", "55").returncode == 0
    for espece in ("serveurs", "ips", "volumes"):
        (mac / "scaleway" / espece).write_text("")
    monkeypatch.setenv("FAKE_TERMINATE_ABSENT", "1")
    fait = oi("close")
    assert fait.returncode == 0, fait.stderr
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["etat"] == "inactive" and etat["fin"]


def test_le_mode_de_securite_ouvre_meme_sur_une_session_restee_active(
        mac, monkeypatch):
    """`OI_DEV_NO_REUSE=1` est le RETOUR ARRIÈRE : il doit rendre exactement
    le comportement d'avant la réutilisation, garde de session compris —
    sinon il ne débloque rien le jour où la réutilisation coince."""
    assert oi("up", "55").returncode == 0
    assert oi("campagne", "c1", "--", "faire-le-travail").returncode == 0
    monkeypatch.setenv("OI_DEV_NO_REUSE", "1")
    (mac / "scaleway" / "serveurs").write_text("")       # projet vidé
    (mac / "scaleway" / "ips").write_text("")
    (mac / "scaleway" / "volumes").write_text("")
    fait = oi("up", "30")
    assert fait.returncode == 0, fait.stderr
    assert "instance server create" in _journal(mac, "scw.log")
    # `ouvrir` REFUSE une session qui n'est pas inactive : un registre neuf,
    # actif, au compteur remis à zéro, prouve que l'ancienne a été close —
    # un simple contournement de la garde ne pourrait pas le produire.
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["etat"] == "active" and etat["fin"] is None
    assert etat["campagnes"] == [] and etat["compteur"] == 0


def test_le_garde_nomme_le_passage_du_balayeur_et_son_etat(mac, monkeypatch):
    """Un refus qui ne dit ni quel passage a échoué ni sur quoi oblige à
    deviner s'il faut attendre ou réparer."""
    monkeypatch.setenv("FAKE_RUN_ETAT", "failed")
    monkeypatch.setenv("FAKE_RUN_ID", "run-42")
    fait = oi("up", "55")
    assert fait.returncode != 0
    assert "failed" in fait.stderr and "run-42" in fait.stderr, fait.stderr


def test_provision_borne_son_attente_quand_la_machine_ne_repond_pas(
        mac, monkeypatch):
    """56 minutes perdues dans le vide sur une machine qui n'a jamais
    répondu : l'attente est bornée, et le refus nomme le serveur."""
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("FAKE_SSH_INJOIGNABLE", "1")
    fait = oi("provision")
    assert fait.returncode != 0
    assert "srv-1" in fait.stderr and "joignable" in fait.stderr, fait.stderr
    # LA BORNE SE PROUVE PAR LE BUDGET CONSOMMÉ : un message d'échec finit
    # aussi par arriver sans borne, après les 56 minutes qu'on refuse.
    assert len(_journal(mac, "ssh.log").splitlines()) == 3   # OI_DEV_TRIES


def test_une_suppression_refusee_sur_un_catalogue_illisible_ne_conclut_rien(
        mac, monkeypatch):
    """Le pire des faux succès : une panne d'outil fait échouer la
    suppression ET la vérification. Conclure « disparu » de ce double échec
    refermerait le registre sur une machine peut-être vivante, et facturée."""
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("FAKE_TERMINATE_ABSENT", "1")
    monkeypatch.setenv("FAKE_SCW_PANNE", "1")
    fait = oi("down")
    assert fait.returncode != 0
    assert "absence n'est pas prouvée" in fait.stderr, fait.stderr
    assert not (mac / "state" / "deleted").exists()


def test_la_suppression_normale_emet_terminate_et_non_delete(mac):
    """Le verbe réellement émis est fixé ici : la doublure accepte les deux,
    un changement silencieux de verbe se verrait donc seulement dans ce test."""
    assert oi("up", "55").returncode == 0
    assert oi("down").returncode == 0
    lignes = [l for l in _journal(mac, "scw.log").splitlines()
              if "instance server terminate srv-1" in l
              or "instance server delete srv-1" in l]
    assert len(lignes) == 1 and "terminate" in lignes[0], lignes


def test_provision_sans_machine_refuse_tout_de_suite(mac):
    """Borner l'attente ne doit pas faire attendre là où l'on savait déjà :
    sans session, il n'y a rien à joindre — cinq minutes en production."""
    fait = oi("provision")
    assert fait.returncode != 0
    assert "aucune machine" in fait.stderr, fait.stderr
    assert not (mac / "ssh.log").exists() or not _journal(mac, "ssh.log").strip()
