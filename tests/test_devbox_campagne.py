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
    assert "ulimit -n 65536 && export TMPDIR=/tmp/oi-campagne-c1 && faire-le-travail" in ssh, ssh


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


# --- ce que l'essai à 24 travailleurs a trouvé (ad5f2dfc, 2026-11-24) ------------------------------------------------

def test_le_tmpdir_vaut_pour_toute_une_commande_composee(mac, tmp_path):
    """Posé en préfixe, `TMPDIR=… $*` ne valait que pour le PREMIER maillon d'une commande composée : l'essai à 24
    travailleurs a bâti ses arbres directement sous /tmp. La preuve rejoue la fin du script émis — sans la limite de
    fichiers, propre à la machine — et lit le TMPDIR que voit le dernier maillon."""
    sortie = tmp_path / "vu"
    assert oi("up", "55").returncode == 0
    assert oi("campagne", "c1", "--", f"true && printenv TMPDIR > {sortie}").returncode == 0
    fin = _journal(mac, "ssh.log").rsplit("ulimit -n 65536 && ", 1)[1].strip()
    rejoue = subprocess.run(["bash", "-c", fin], capture_output=True, text=True)
    assert rejoue.returncode == 0, rejoue.stderr
    assert sortie.read_text().strip() == "/tmp/oi-campagne-c1"


COMMANDE = ('test "$(git rev-parse HEAD)" = ad5f2dfc && PYTHONPATH=src /home/oi/venv-campagne/bin/python '
            "scripts/mutate_execution.py --workers 24 --out /home/oi/M.json > /root/l'essai.log 2>&1")


def test_une_campagne_oi_tourne_sans_privilege_dans_un_arbre_a_elle(mac):
    """En root, tout dossier est inscriptible : `orders/mainnet_go.py` refuse alors la version installée, et le socle
    du chemin d'ordre était rouge sur 26 tests. `--oi` lance la commande sous `oi`, dans un clone autonome chez lui
    (il ne lit pas /root), la limite de fichiers levée avant de quitter root, son HOME, son USER et son TMPDIR."""
    assert oi("up", "55").returncode == 0
    fait = oi("campagne", "q1", "--oi", "--", COMMANDE)
    assert fait.returncode == 0, fait.stderr
    script = _journal(mac, "ssh.log").rsplit("set -eo pipefail", 1)[1]
    assert "rm -rf /home/oi/campagnes/q1 /tmp/oi-campagne-q1" in script
    assert "git clone -q --no-hardlinks /root/openinterests /home/oi/campagnes/q1" in script
    assert "--shared" not in script
    lance = script.split("cd /home/oi/campagnes/q1 && ", 1)[1]
    assert lance.startswith("ulimit -n 65536 && chown -R oi:oi /home/oi/campagnes/q1 /tmp/oi-campagne-q1 && setpriv "
                            "--reuid=oi --regid=oi --init-groups env HOME=/home/oi USER=oi LOGNAME=oi "
                            "TMPDIR=/tmp/oi-campagne-q1 PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright "
                            "bash -eo pipefail -c "), lance


def test_la_commande_d_une_campagne_oi_arrive_intacte(mac):
    """La commande passe une frontière de plus (`bash -c` sous `oi`) : citée une fois, elle doit arriver telle
    qu'écrite — substitution, guillemets, apostrophe et redirections compris, rien d'évalué en chemin."""
    assert oi("up", "55").returncode == 0
    assert oi("campagne", "q1", "--oi", "--", COMMANDE).returncode == 0
    citee = _journal(mac, "ssh.log").rsplit("bash -eo pipefail -c ", 1)[1].strip()
    relue = subprocess.run(["bash", "-c", f"printf %s {citee}"], capture_output=True, text=True)
    assert relue.returncode == 0, relue.stderr
    assert relue.stdout == COMMANDE


def _paquets(texte: str) -> set:
    import re
    return {p.split("==")[0].strip("'\"\\") for p in re.findall(r"--with (\S+)", texte)}


def test_l_interprete_de_campagne_porte_les_paquets_de_la_voie_navigateur_de_la_ci():
    """Un test de rendu ignoré faute de navigateur laissait survivre une mutation du JavaScript du graphique que ce
    test tue (`market/chart.py`, « a level on B is named twice in the chart »). L'interprète de campagne porte ce
    que la voie navigateur de la CI installe (sauf pytest-xdist : la campagne parallélise par arbres), Playwright à
    la version des navigateurs installés, ceux-ci lisibles par `oi`."""
    from pathlib import Path
    racine = Path(__file__).resolve().parents[1]
    nuit = (racine / ".github/workflows/browser-nightly.yml").read_text()
    ci = _paquets(next(l for l in nuit.splitlines() if "python -m pytest tests" in l and "playwright" in l))
    assert {"pytest", "pyyaml", "playwright", "pillow"} <= ci, ci
    provision = (DEVBOX / "provision.sh").read_text()
    installe = provision.split("--python /home/oi/venv-campagne/bin/python", 1)[1].split("\n\n", 1)[0]
    assert ci - {"pytest-xdist"} <= {p.split("==")[0].strip("'\"\\") for p in installe.split()}, installe
    assert '"playwright==$PLAYWRIGHT"' in installe
    assert 'uv tool run --python 3.12 --from "playwright==$PLAYWRIGHT"' in provision
    assert "export PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright" in provision
    assert "chmod -R a+rX /opt/ms-playwright" in provision and "chmod -R a+rX /opt/uv-python" in provision
    assert "/root/venv-campagne" not in provision


def test_une_prolongation_deplace_le_bail_et_l_etiquette_et_admet_la_campagne_complete(mac, monkeypatch):
    """Revue Codex de c2007d8b (P2) : `up` borne le bail à 240 min et l'admission exige la durée PLUS la marge — la
    campagne complète de 240 min n'était jamais admise. `prolonger` déplace le registre ET l'étiquette `expires=` du
    balayeur (et la garde locale, absente en scène) ; la campagne est alors admise."""
    assert oi("up", "240").returncode == 0
    monkeypatch.setenv("OI_DEV_CAMPAGNE_MIN", "240")
    refus = oi("campagne", "q1", "--", "true")
    assert refus.returncode != 0 and "min nécessaires" in refus.stderr, refus.stderr
    avant = json.loads((mac / "state" / "session.json").read_text())
    assert avant["verrou"] is None
    fait = oi("prolonger", "60", "campagne complète de qualification")
    assert fait.returncode == 0, fait.stderr
    apres = json.loads((mac / "state" / "session.json").read_text())
    assert apres["expire_a"] == avant["expire_a"] + 60 * MIN
    assert apres["prolongations"][-1]["motif"] == "campagne complète de qualification"
    assert f"expires={apres['expire_a']}" in (mac / "scaleway" / "etiquettes").read_text()
    admise = oi("campagne", "q1", "--", "true")
    assert admise.returncode == 0, admise.stderr


def test_une_prolongation_sans_motif_ou_pendant_une_campagne_est_refusee(mac):
    assert oi("up", "55").returncode == 0
    sans = oi("prolonger", "60", "")
    assert sans.returncode != 0 and "motif" in sans.stderr
    chemin = mac / "state" / "session.json"
    s = json.loads(chemin.read_text())
    s["verrou"] = {"campagne": "c1", "depuis": s["debut_facturation"], "battement": s["debut_facturation"]}
    chemin.write_text(json.dumps(s))
    pendant = oi("prolonger", "60", "en pleine campagne")
    assert pendant.returncode != 0 and "avant de la lancer" in pendant.stderr
    assert json.loads(chemin.read_text())["expire_a"] == s["expire_a"]
