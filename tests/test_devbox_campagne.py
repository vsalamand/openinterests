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

import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
DEVBOX = REPO / "scripts" / "devbox"


def _module(nom):
    spec = importlib.util.spec_from_file_location(nom, DEVBOX / f"{nom}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


session = _module("session")

T0 = 1_789_000_000          # le début de facturation de toutes les scènes
MIN = 60


def _ouverte(bail_min=55, maintenant=T0):
    return session.ouvrir(serveur="srv-1", ip="ip-1", volume="vol-1",
                          bail_s=bail_min * MIN, maintenant=maintenant)


def _campagne(s, nom, debut, duree_min=18):
    session.demarrer(s, nom, duree_min * MIN, debut)
    session.battre(s, debut + 60)
    session.terminer(s, "succes", debut + duree_min * MIN)
    return s


# ============================================================================
# LE SHELL, CONTRE UN FAUX `scw` ET UN FAUX `ssh` STRICTS
# ============================================================================

FAUX_SCW = r"""#!/bin/sh
echo "$*" >> "$OI_FAKE_LOG"
case "$*" in
  *"instance server create"*)
    : > "$OI_FAKE_LOG.cree"      # le volume n'existe qu'APRÈS la création
    echo '{"id":"srv-1","creation_date":"2026-09-17T20:00:00.00000Z"}' ;;
  *"instance server wait"*) exit 0 ;;
  *"instance server get srv-1 zone=fr-par-1 -o json"*)
    # LA FORME RÉELLE DE LA CLI, relevée sur la machine du 2026-09-18 :
    # ni `public_ip`, ni `volumes` — `public_ips` et `Volumes`.
    echo '{"public_ips":[{"address":"1.2.3.4"}],"Volumes":{"0":{"id":"vol-1"}}}' ;;
  *"block volume list zone=fr-par-1 -o json")
    if [ -f "$OI_FAKE_LOG.cree" ]; then echo "${FAKE_VOLUMES:-[]}"; else echo '[]'; fi ;;
  *"instance server get srv-1 zone=fr-par-1") [ -n "$FAKE_STUCK" ] || exit 1 ;;
  *"instance server update srv-1"*)
    [ -z "$FAKE_UPDATE_FAILS" ] || exit 1
    # FAKE_UPDATE_AFTER : la première pose réussit, la suivante échoue —
    # et cet échec est SIGNALÉ, ce qui libère la fausse campagne. Aucune
    # attente temporisée : la scène est ordonnée, pas chronométrée.
    if [ -n "$FAKE_UPDATE_AFTER" ]; then
      if [ -f "$OI_SYNC.pose" ]; then exit 1; fi
      : > "$OI_SYNC.pose"
    fi
    echo '{}' ;;
  *"instance server terminate srv-1"*)
    rm -f "$OI_FAKE_LOG.cree"    # terminate emporte le volume et l'IP
    echo '{}' ;;
  *"server-type list"*) echo '[{"name":"PRO2-S","hourly_price":{"units":0,"nanos":223380000}}]' ;;
  *"instance ip list zone=fr-par-1 -o json") echo "${FAKE_IPS:-[]}" ;;
  *" list zone=fr-par-1 -o json") echo '[]' ;;
  *"jobs definition list -o json") echo '[{"name":"oi-dev-sweeper","id":"job-1"}]' ;;
  *"jobs run list"*) echo '[{"state":"succeeded"}]' ;;
  *) echo "APPEL scw NON DÉCLARÉ: $*" >&2; exit 99 ;;
esac
"""

FAUX_SSH = r"""#!/bin/sh
shift 2            # -F <config>
echo "$*" >> "$OI_SSH_LOG"
# LA CAMPAGNE SIGNALE SON DÉMARRAGE, PUIS ATTEND SON SIGNAL DE LIBÉRATION.
# C'est ce qui rend la scène du battement perdu ordonnée : la tentative de
# battement a lieu pendant que la campagne tourne, jamais après sa fin.
if [ -n "${OI_SYNC:-}" ]; then
  : > "$OI_SYNC.demarree"
  n=0
  while [ ! -f "$OI_LIBERE" ] && [ "$n" -lt 600 ]; do n=$((n + 1)); sleep 0.05; done
fi
exit 0
"""


@pytest.fixture
def mac(tmp_path, monkeypatch):
    binaire, etat = tmp_path / "bin", tmp_path / "state"
    binaire.mkdir()
    etat.mkdir()
    for nom, corps in (("scw", FAUX_SCW), ("ssh", FAUX_SSH)):
        fichier = binaire / nom
        fichier.write_text(corps)
        fichier.chmod(0o755)
    monkeypatch.setenv("PATH", f"{binaire}:{os.environ['PATH']}")
    monkeypatch.setenv("OI_DEV_STATE", str(etat))
    monkeypatch.setenv("OI_FAKE_LOG", str(tmp_path / "scw.log"))
    monkeypatch.setenv("OI_SSH_LOG", str(tmp_path / "ssh.log"))
    monkeypatch.delenv("OI_SYNC", raising=False)   # scène ordonnée : opt-in
    monkeypatch.setenv("OI_LIBERE", str(etat / "battement"))
    monkeypatch.setenv("OI_DEV_SETTLE", "0")
    monkeypatch.setenv("OI_DEV_POLL", "0")
    monkeypatch.setenv("OI_DEV_TRIES", "3")
    monkeypatch.setenv("OI_DEV_GUARD", "0")      # pas de garde en test
    # Le volume attaché, sous la forme que la CLI rend réellement.
    monkeypatch.setenv("FAKE_VOLUMES", json.dumps([{
        "id": "vol-1", "status": "in_use",
        "references": [{"product_resource_type": "instance_server",
                        "product_resource_id": "srv-1"}]}]))
    for var in ("FAKE_STUCK", "FAKE_UPDATE_FAILS", "FAKE_UPDATE_AFTER"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.delenv("OI_DEV_NO_REUSE", raising=False)
    return tmp_path


def oi(*args, **kw):
    return subprocess.run(["bash", str(DEVBOX / "oi-dev.sh"), *args],
                          capture_output=True, text=True, timeout=60, **kw)


def _journal(mac, nom):
    chemin = mac / nom
    return chemin.read_text() if chemin.exists() else ""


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
        assert f"TMPDIR=/root/tmp/{nom}" in ssh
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
    # relâché à la fin : plus de campagne annoncée sur la machine
    assert scw.rstrip().splitlines()[-1].count("campagne=") == 0 or \
        "campagne=" not in scw.rstrip().splitlines()[-1]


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
    assert etat["campagnes"][-1]["issue"] == "battement-perdu"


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


def test_up_enregistre_le_volume_reellement_attache(mac, monkeypatch):
    """Défaut trouvé sur la frontière réelle le 2026-09-18 : la CLI rend
    `Volumes`, pas `volumes`. Le volume n'était donc jamais enregistré, la
    session naissait `nettoyage` et refusait toute campagne — la
    réutilisation était morte sans qu'aucune doublure ne le dise."""
    monkeypatch.setenv("FAKE_VOLUMES", json.dumps([{
        "id": "vol-reel", "status": "in_use",
        "references": [{"product_resource_type": "instance_server",
                        "product_resource_id": "srv-1"}]}]))
    assert oi("up", "55").returncode == 0
    etat = json.loads((mac / "state" / "session.json").read_text())
    assert etat["ressources"]["volume"] == "vol-reel"
    assert etat["etat"] == "active", "une session sans volume refuse tout"
