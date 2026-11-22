"""LES CAMPAGNES D'UNE SESSION, VUES DE LA COMMANDE.

Le registre décide (`tests/test_devbox_session.py`) ; ici, c'est la
commande qui est jugée : une seule instance pour plusieurs campagnes, un
arbre neuf à chaque fois, un verrou posé sur le serveur pour le balayeur,
et aucune panne avalée.

Faux `scw`, faux `ssh` et faux registre STRICTS : un appel non déclaré
fait échouer le test. **Les scènes concurrentes sont ordonnées par des
signaux de fichiers, jamais par une durée.**
"""
from __future__ import annotations

import json
import subprocess

import pytest

from tests.devbox_double import (DEVBOX, MIN, T0, _journal, _module, mac, oi,
                                  session)  # noqa: F401 — `mac` est une fixture


# ============================================================================
# LE CYCLE DE VIE D'UNE SESSION, VU DE LA COMMANDE
# ============================================================================

def test_trois_campagnes_du_shell_ne_creent_qu_une_instance(mac):
    """PREUVE 1, côté commande : `up` une fois, trois campagnes, `close`
    une fois — une création, une suppression."""
    assert oi("up", "55").returncode == 0
    for nom in ("c1", "c2", "c3"):
        fait = oi("campagne", nom, "--", "echo", nom)
        assert fait.returncode == 0, fait.stderr
    assert oi("close").returncode == 0
    scw = _journal(mac, "scw.log")
    assert scw.count("instance server create") == 1
    assert scw.count("instance server terminate") == 1
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["compteur"] == 3 and etat["etat"] == "inactive"


def test_chaque_campagne_recoit_un_arbre_neuf_et_un_tmpdir_propre(mac):
    """PREUVE 3. Un arbre de travail neuf par campagne, un TMPDIR propre,
    et aucun cache d'une campagne précédente."""
    assert oi("up", "55").returncode == 0
    for nom in ("c1", "c2"):
        fait = oi("campagne", nom, "--", "echo", nom)
        assert fait.returncode == 0, fait.stderr
    ssh = _journal(mac, "ssh.log")
    for nom in ("c1", "c2"):
        assert f"rm -rf /root/campagnes/{nom}" in ssh
        assert f"git clone" in ssh and f"/root/campagnes/{nom}" in ssh
        assert f"TMPDIR=/tmp/oi-campagne-{nom}" in ssh
    assert "__pycache__" in ssh


def test_une_fermeture_explicite_supprime_toutes_les_ressources(mac):
    """PREUVE 5. `close` supprime serveur, IP et volumes, prouve
    l'inventaire vide, et clôt la session."""
    assert oi("up", "55").returncode == 0
    fait = oi("close")
    assert fait.returncode == 0, fait.stderr
    assert "project empty" in fait.stdout
    scw = _journal(mac, "scw.log")
    assert "with-ip=true with-block=true" in scw
    assert json.loads((mac / "state" / "session.json").read_text())["etat"] \
        == "inactive"


def test_le_mode_de_securite_retrouve_une_instance_par_campagne(mac,
                                                                monkeypatch):
    """PREUVE 12. `OI_DEV_NO_REUSE=1` : création et destruction par
    campagne, comme avant ce chantier."""
    monkeypatch.setenv("OI_DEV_NO_REUSE", "1")
    for nom in ("c1", "c2"):
        fait = oi("campagne", nom, "--", "echo", nom)
        assert fait.returncode == 0, fait.stderr
    scw = _journal(mac, "scw.log")
    assert scw.count("instance server create") == 2
    assert scw.count("instance server terminate") == 2


def test_une_campagne_pose_le_verrou_et_le_battement_sur_le_serveur(mac):
    """Le balayeur ne lit que Scaleway : le verrou et le battement doivent
    donc être visibles sur les étiquettes du serveur."""
    assert oi("up", "55").returncode == 0
    assert oi("campagne", "c1", "--", "echo", "un").returncode == 0
    scw = _journal(mac, "scw.log")
    assert "tags.2=campagne=c1" in scw and "tags.3=heartbeat=" in scw
    # L'INVARIANT QUE LE BALAYEUR SUPPOSE : un verrou ne voyage jamais sans
    # son battement. Un `campagne=` seul serait lu comme un propriétaire
    # disparu, sans fenêtre de grâce — le shell ne le produit jamais.
    for pose in (l for l in scw.splitlines() if "campagne=" in l):
        assert "heartbeat=" in pose, pose
    # ET SURTOUT L'EFFET DURABLE : les étiquettes que la machine PORTE à la
    # fin, relues de la doublure, ne déclarent plus aucune campagne — un
    # verrou oublié ferait supprimer par le balayeur une session vivante.
    portees = (mac / "scaleway" / "etiquettes").read_text()
    assert "expires=" in portees and "campagne=" not in portees, portees


def test_un_verrou_qui_ne_se_pose_pas_arrete_la_campagne(mac, monkeypatch):
    """Constat du gate : sans l'étiquette, le balayeur ne distingue plus
    cette campagne d'une session abandonnée. Démarrer quand même, c'est
    travailler sans le seul signal qui protège la machine."""
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("FAKE_UPDATE_FAILS", "1")
    fait = oi("campagne", "c1", "--", "echo", "un")
    assert fait.returncode != 0 and "verrou" in fait.stderr, fait.stderr
    assert "git clone" not in _journal(mac, "ssh.log")
    # le verrou du registre est relâché : la session reste utilisable
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["verrou"] is None and etat["campagnes"][-1]["issue"]


def test_un_battement_perdu_est_dit_et_rend_la_campagne_en_echec(mac,
                                                                 monkeypatch):
    """Constat du gate : un battement qui se fige en silence laisse le
    balayeur supprimer la machine vingt minutes plus tard, sans que
    personne ait vu passer la panne.

    SCÈNE ORDONNÉE, JAMAIS CHRONOMÉTRÉE : la campagne signale son
    démarrage et attend ; le battement tente sa pose ; la doublure la fait
    échouer et signale l'échec ; la campagne est alors libérée. Une
    première version dormait deux secondes — verte sur ce Mac, rouge en
    CI, où la campagne finissait avant le premier battement.
    """
    monkeypatch.setenv("OI_DEV_BATTEMENT", "0")
    monkeypatch.setenv("OI_SYNC", str(mac / "sync"))
    assert oi("up", "55").returncode == 0
    monkeypatch.setenv("FAKE_UPDATE_AFTER", "1")   # la 2e pose échoue
    fait = oi("campagne", "c1", "--", "faire-le-travail")
    assert (mac / "sync.demarree").exists(), "la campagne n'a pas démarré"
    assert fait.returncode != 0 and "battement" in fait.stderr, fait.stderr
    etat = json.loads((mac / "state" / "session.json").read_text())
    # la levée échoue de la même panne d'étiquette : les DEUX causes
    # sont conservées, et la PREMIÈRE reste en tête
    assert etat["campagnes"][-1]["issue"] == \
        "battement-perdu+verrou-non-leve"


def test_up_enregistre_le_volume_reellement_attache(mac, monkeypatch):
    """Défaut trouvé sur la frontière réelle le 2026-09-18 : la CLI rend
    `Volumes`, pas `volumes`. Le volume n'était donc jamais enregistré, la
    session naissait `nettoyage` et refusait toute campagne — la
    réutilisation était morte sans qu'aucune doublure ne le dise."""
    assert oi("up", "55").returncode == 0
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["ressources"]["volume"] == "vol-1"
    assert etat["etat"] == "active", "une session sans volume refuse tout"


# --- ce que la première utilisation réelle a trouvé (2026-09-18) -------------

def test_une_campagne_place_son_tmpdir_en_memoire(mac):
    """Le TMPDIR d'une campagne allait sur le disque RÉSEAU (`/root/tmp`),
    là où `docs/DEVBOX.md` dit lui-même qu'une campagne « attendait ses
    écritures et tournait douze fois plus lentement ». Mesure de la session
    produit : cinq mutants par 90 s, ~356 min estimées, contre 1 575 s la
    veille — la réutilisation rendait la machine inutilisable."""
    assert oi("up", "55").returncode == 0
    assert oi("campagne", "c1", "--", "faire-le-travail").returncode == 0
    ssh = _journal(mac, "ssh.log")
    assert "TMPDIR=/tmp/" in ssh, ssh
    assert "/root/tmp" not in ssh, "TMPDIR laissé sur le disque réseau"
    assert "/tmp/oi-campagne-c1" in ssh.split("rm -rf", 1)[1], \
        "un TMPDIR qui survit contamine la campagne suivante"


def test_une_campagne_ouvre_assez_de_fichiers(mac):
    """2026-11-22, sur 025d6e10 : la limite de 1 024 fichiers ouverts du système a fait tomber la suite de référence
    sur « Too many open files » — 65 536, comme la CI, est posée par la commande de campagne elle-même."""
    assert oi("up", "55").returncode == 0
    assert oi("campagne", "c1", "--", "faire-le-travail").returncode == 0
    ssh = _journal(mac, "ssh.log")
    assert "ulimit -n 65536 && TMPDIR=/tmp/oi-campagne-c1 faire-le-travail" in ssh, ssh


def test_un_tuyau_dans_la_commande_ne_masque_pas_son_echec(mac):
    """Une campagne MORTE a été enregistrée `succes` : le script distant
    tournait en `set -e` sans `pipefail`, donc un `| tee | tail` chez
    l'appelant ne rendait que le statut de `tail`. Un registre qui croit un
    statut qu'il n'a pas vérifié, c'est le défaut que cette livraison ferme.

    La preuve porte sur l'EFFET de l'option, pas sur sa présence : le
    script émis est rejoué tel quel, avec une commande qui meurt dans un
    tuyau, et son code de sortie doit être non nul."""
    assert oi("up", "55").returncode == 0
    assert oi("campagne", "c1", "--", "faire-le-travail").returncode == 0
    emis = [l for l in _journal(mac, "ssh.log").splitlines() if "set -e" in l]
    assert emis, "aucun script distant émis"
    entete = emis[-1].split("oi-dev ", 1)[1].split("rm -rf", 1)[0]
    mort = subprocess.run(["bash", "-c", f"{entete}\nfalse | tail -1"],
                          capture_output=True, text=True)
    assert mort.returncode != 0, "un tuyau masque encore la mort de la commande"
