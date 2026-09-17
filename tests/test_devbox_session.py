"""UNE SESSION SCALEWAY, PLUSIEURS CAMPAGNES — et une seule unité horaire.

Scaleway facture chaque ressource à l'heure entamée. Une instance par
campagne a coûté quatre unités pour deux heures de calcul réel le
2026-09-17. La session devient l'unité économique : plusieurs campagnes
séquentielles et isolées sur la même machine, une expiration qui ne se
prolonge jamais en silence, et un rapport qui compte la session une fois.

Horloge simulée, API Scaleway STRICTE : un appel non déclaré fait échouer
le test au lieu de rendre une valeur plausible.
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
# LE REGISTRE : ADMISSION, VERROU, COMPTABILITÉ
# ============================================================================

def test_trois_campagnes_ne_creent_qu_une_instance_et_une_suppression():
    """PREUVE 1. Trois campagnes dans une fenêtre de moins de 60 minutes :
    une seule instance, supprimée une seule fois, une seule unité."""
    s = _ouverte()
    for n, debut in enumerate((T0 + 60, T0 + 17 * MIN, T0 + 33 * MIN), 1):
        _campagne(s, f"c{n}", debut, duree_min=15)
    session.fermer(s, T0 + 50 * MIN)
    assert s["compteur"] == 3 and len(s["campagnes"]) == 3
    assert s["ressources"] == {"serveur": "srv-1", "ip": "ip-1",
                               "volume": "vol-1"}
    assert s["etat"] == "inactive"
    assert [c["issue"] for c in s["campagnes"]] == ["succes"] * 3


def test_une_seconde_campagne_est_refusee_tant_que_le_verrou_tient():
    """PREUVE 2. Une seule campagne à la fois : le verrou est le registre,
    pas une intention."""
    s = _ouverte()
    session.demarrer(s, "c1", 18 * MIN, T0 + 60)
    with pytest.raises(session.Refus) as refus:
        session.demarrer(s, "c2", 18 * MIN, T0 + 120)
    assert "c1" in str(refus.value)
    session.terminer(s, "succes", T0 + 10 * MIN)
    session.demarrer(s, "c2", 18 * MIN, T0 + 11 * MIN)
    assert s["verrou"]["campagne"] == "c2"


@pytest.mark.parametrize("depart,admise", [
    (T0 + 30 * MIN, True),          # 18 min + 5 de nettoyage tiennent
    (T0 + 33 * MIN, False),         # il ne reste que 22 min
    (T0 + 54 * MIN, False),
])
def test_une_campagne_qui_ne_tient_pas_avant_l_expiration_est_refusee(
        depart, admise):
    """PREUVE 4. La fenêtre restante doit couvrir la durée bornée ET la
    marge de nettoyage. On ne tue pas une campagne pour tenir l'heure : on
    refuse de la démarrer trop tard."""
    s = _ouverte()
    ok, motif = session.admet(s, 18 * MIN, depart)
    assert ok is admise, motif
    if not admise:
        assert "expiration" in motif
        with pytest.raises(session.Refus):
            session.demarrer(s, "c1", 18 * MIN, depart)


def test_une_expiration_ne_se_prolonge_pas_en_silence():
    """L'expiration absolue est le garde-fou : toute extension porte son
    motif, et l'expiration d'origine reste lisible."""
    s = _ouverte()
    origine = s["expire_a"]
    session.prolonger(s, 20, "seconde campagne", T0 + 30 * MIN)
    assert s["expire_a"] == origine + 20 * MIN
    assert s["prolongations"] == [{"minutes": 20, "motif": "seconde campagne",
                                   "a": T0 + 30 * MIN}]


def test_une_creation_partielle_est_nettoyee():
    """PREUVE 6. Un serveur créé sans son IP, ou une panne pendant la
    suppression : ce qui existe est nommé pour être supprimé, et la session
    n'est jamais déclarée active."""
    s = session.ouvrir(serveur="srv-1", ip=None, volume=None,
                       bail_s=55 * MIN, maintenant=T0)
    assert s["etat"] == "nettoyage"
    assert session.a_nettoyer(s) == [("serveur", "srv-1")]
    with pytest.raises(session.Refus):
        session.demarrer(s, "c1", 18 * MIN, T0 + 60)


def test_les_bornes_sont_ecrites_une_seule_fois():
    """La borne d'orphelin est la même des deux côtés : le registre et le
    balayeur indépendant, qui ne peut pas importer le registre."""
    balayeur = _module("sweeper")
    assert balayeur.ORPHELIN == session.ORPHELIN_S


# ============================================================================
# LE SHELL, CONTRE UN FAUX `scw` ET UN FAUX `ssh` STRICTS
# ============================================================================

FAUX_SCW = r"""#!/bin/sh
echo "$*" >> "$OI_FAKE_LOG"
case "$*" in
  *"instance server create"*) echo '{"id":"srv-1","creation_date":"2026-09-17T20:00:00.00000Z"}' ;;
  *"instance server wait"*) exit 0 ;;
  *"instance server get srv-1 zone=fr-par-1 -o json"*)
    echo '{"public_ip":{"address":"1.2.3.4"},"volumes":{"0":{"id":"vol-1"}}}' ;;
  *"instance server get srv-1 zone=fr-par-1") [ -n "$FAKE_STUCK" ] || exit 1 ;;
  *"instance server update srv-1"*)
    [ -z "$FAKE_UPDATE_FAILS" ] || exit 1
    # FAKE_UPDATE_AFTER : la première pose réussit, la suivante échoue —
    # et cet échec est SIGNALÉ, ce qui libère la fausse campagne. Aucune
    # attente temporisée : la scène est ordonnée, pas chronométrée.
    if [ -n "$FAKE_UPDATE_AFTER" ]; then
      if [ -f "$OI_SYNC.pose" ]; then : > "$OI_SYNC.echec-observe"; exit 1; fi
      : > "$OI_SYNC.pose"
    fi
    echo '{}' ;;
  *"instance server terminate srv-1"*) echo '{}' ;;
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
  while [ ! -f "$OI_SYNC.echec-observe" ] && [ "$n" -lt 600 ]; do
    n=$((n + 1)); sleep 0.05
  done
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
    monkeypatch.setenv("OI_DEV_SETTLE", "0")
    monkeypatch.setenv("OI_DEV_POLL", "0")
    monkeypatch.setenv("OI_DEV_TRIES", "3")
    monkeypatch.setenv("OI_DEV_GUARD", "0")      # pas de garde en test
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
